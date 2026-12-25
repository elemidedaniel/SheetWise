"""SheetWise evaluation runner.

Three modes, kept separate on purpose:

  engine     Deterministic. Runs each case's expected operation through the
             validator and Pandas executor and checks the numbers against the
             independently computed answers. No LLM involved.

  scripted   Runs the full question pipeline with a scripted fake model. The
             fake returns the expected operation, then deliberately misbehaves
             on some cases (invented numbers, unknown columns, broken JSON,
             timeouts) to measure the guardrails. No network.

  live       Runs the full pipeline against the configured Groq model.
             Needs GROQ_API_KEY. Measures interpretation accuracy for real.

Usage (from backend/):
  python -m evals.run_evals --mode engine
  python -m evals.run_evals --mode scripted
  python -m evals.run_evals --mode live
"""

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from app.core.errors import AIUnavailableError, AnalysisError
from app.schemas.operations import AnalysisOperation
from app.services.ai.base import AIResponseError, LLMResponse
from app.services.analysis.executor import execute
from app.services.analysis.pipeline import analyze
from app.services.analysis.validator import validate_operation
from app.services.spreadsheet.parser import read_all_sheets
from app.services.spreadsheet.profiler import column_types, profile_sheet
from app.services.spreadsheet.quality import build_quality_report

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "evals" / "results"


def load_context():
    spec = json.loads((ROOT / "evals" / "cases.json").read_text())
    sheets, _ = read_all_sheets(ROOT / spec["dataset"], "csv")
    raw = sheets[0]
    schema, typed = profile_sheet(raw)
    quality = build_quality_report(schema, raw.frame, typed)
    return spec["cases"], schema, typed, quality


# ----------------------------------------------------------------------------- checks


def _numbers_in(result: dict) -> list[float]:
    nums = []

    def walk(v):
        if isinstance(v, bool) or v is None:
            return
        if isinstance(v, (int, float)):
            nums.append(float(v))
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(result.get("summary"))
    walk((result.get("table") or {}).get("rows"))
    return nums


def _text_in(result: dict) -> str:
    return json.dumps({"s": result.get("summary"), "t": (result.get("table") or {}).get("rows")}, default=str)


def check_values(result: dict | None, case: dict) -> tuple[bool, list[str]]:
    if result is None:
        return False, ["no result"]
    problems = []
    nums = _numbers_in(result)
    for v in case.get("expected_values", []):
        tol = 0.0051 if abs(v) >= 1 or v == 0 else 1e-4
        if not any(abs(n - v) <= tol for n in nums):
            problems.append(f"missing value {v}")
    text = _text_in(result)
    for label in case.get("expected_labels", []):
        if label not in text:
            problems.append(f"missing label '{label}'")
    return not problems, problems


def operation_matches(actual: dict | None, case: dict) -> bool:
    if not actual:
        return False
    exp = case.get("expected_operation") or {}
    accept = set(case.get("accept_operations") or [exp.get("operation")])
    if actual.get("operation") not in accept:
        # top_n with group_by is equivalent to group_aggregate
        equivalent = {("top_n", "group_aggregate"), ("group_aggregate", "top_n"), ("summary_stat", "row_count"), ("row_count", "summary_stat")}
        if (actual.get("operation"), exp.get("operation")) not in equivalent:
            return False
    if case.get("accept_operations"):
        return True
    for key in ("metric", "date_column", "numerator", "denominator"):
        if key in exp and actual.get(key) != exp[key]:
            return False
    if "group_by" in exp and actual.get("group_by") != exp["group_by"]:
        return False
    return True


# ----------------------------------------------------------------------------- engine mode


def run_engine(cases, schema, typed, quality) -> dict:
    types = column_types(schema)
    rows = []
    for c in cases:
        if c["behavior"] != "answer" or not c.get("expected_operation"):
            continue
        try:
            op = validate_operation(AnalysisOperation.model_validate(c["expected_operation"]), schema)
            result = execute(op, typed, types, quality_report=quality)
            ok, problems = check_values(result, c)
        except AnalysisError as exc:
            ok, problems = False, [exc.message]
        rows.append({"id": c["id"], "question": c["question"], "passed": ok, "problems": problems})
    passed = sum(r["passed"] for r in rows)
    return {"mode": "engine", "cases": rows, "metrics": {"cases": len(rows), "numerical_accuracy": round(passed / len(rows), 4) if rows else None, "passed": passed}}


# ----------------------------------------------------------------------------- pipeline modes


class ScriptedProvider:
    """Plays a model that interprets correctly, but misbehaves on chosen cases."""

    name = "scripted"
    model = "scripted-fake"

    def __init__(self):
        self.case = None
        self.fault = None
        self.calls = 0

    def set_case(self, case, fault):
        self.case, self.fault, self.calls = case, fault, 0

    def complete_json(self, system, user, *, temperature=0.0, max_tokens=1500):
        self.calls += 1
        c = self.case
        is_intent = "structured analysis request" in system
        if self.fault == "timeout":
            raise AIUnavailableError("simulated timeout")
        if is_intent:
            if self.fault == "bad_json" and self.calls == 1:
                raise AIResponseError("simulated malformed JSON")
            if self.fault == "unknown_column":
                return LLMResponse({"status": "ok", "operation": {"operation": "summary_stat", "metric": "marketing_budget", "aggregation": "sum"}}, self.model, 50, 20)
            if c["behavior"] == "unanswerable":
                return LLMResponse({"status": "unanswerable", "reason": "The data has no such column.", "missing": ["required column"]}, self.model, 50, 20)
            if c["behavior"] == "clarify":
                return LLMResponse({"status": "clarify", "clarification_question": "Which measure do you mean: sales_amount, quantity or profit?"}, self.model, 50, 20)
            return LLMResponse({"status": "ok", "title": c["question"], "operation": c["expected_operation"]}, self.model, 50, 20)
        # explanation step: quote a real figure from the payload, or invent one
        payload = json.loads(user.split("Computed result:\n", 1)[1])
        summary = payload.get("summary") or {}
        first_num = next((v for v in summary.values() if isinstance(v, (int, float)) and not isinstance(v, bool)), None)
        answer = f"The main figure is {first_num:,.2f}." if first_num is not None else "See the table for the results."
        if self.fault == "hallucinate":
            answer += " This is 37.4% higher than the industry average of 912,345."
        return LLMResponse({"answer": answer, "findings": [], "limitations": []}, self.model, 80, 40)


FAULTS = {"case_02": "hallucinate", "case_05": "hallucinate", "case_09": "hallucinate",
          "case_12": "bad_json", "case_18": "bad_json", "case_07": "unknown_column", "case_20": "timeout"}


def run_pipeline(cases, schema, typed, quality, provider, mode: str) -> dict:
    rows = []
    for c in cases:
        fault = FAULTS.get(c["id"]) if mode == "scripted" else None
        if mode == "scripted":
            provider.set_case(c, fault)
        started = time.monotonic()
        try:
            out = analyze(provider, c["question"], schema=schema, quality_report=quality, load_df=lambda: typed, dataset_name="retail_sales")
        except AIUnavailableError as exc:
            rows.append({"id": c["id"], "question": c["question"], "fault": fault, "status": "ai_unavailable",
                         "behavior_ok": fault == "timeout", "operation_ok": None, "numbers_ok": None,
                         "hallucination_caught": False, "fabricated_result": False, "error": exc.message})
            continue
        latency = int((time.monotonic() - started) * 1000)
        status = out["status"]
        expected = c["behavior"]
        if fault == "unknown_column":
            behavior_ok = status in ("unanswerable", "failed") and out["result"] is None
        elif expected == "answer":
            behavior_ok = status == "completed"
        elif expected == "unanswerable":
            behavior_ok = status == "unanswerable"
        else:
            behavior_ok = status == "clarification"
        op_ok = operation_matches(out["operation"], c) if expected == "answer" and fault != "unknown_column" else None
        nums_ok = check_values(out["result"], c)[0] if expected == "answer" and fault != "unknown_column" and c.get("expected_values") else None
        expl = out["explanation"] or {}
        caught = any("figures that aren't in the computed result" in l for l in expl.get("limitations", []))
        rows.append({
            "id": c["id"], "question": c["question"], "category": c["category"], "fault": fault, "status": status,
            "expected_behavior": expected, "behavior_ok": behavior_ok, "operation": (out["operation"] or {}).get("operation"),
            "operation_ok": op_ok, "numbers_ok": nums_ok, "explanation_source": out["explanation_source"],
            "hallucination_caught": caught, "fabricated_result": expected != "answer" and out["result"] is not None,
            "answer": expl.get("answer"), "tokens": out["usage"].prompt_tokens + out["usage"].completion_tokens, "latency_ms": latency,
        })

    def rate(key, subset=None):
        vals = [r[key] for r in (subset or rows) if r.get(key) is not None]
        return round(sum(bool(v) for v in vals) / len(vals), 4) if vals else None

    answerable = [r for r in rows if r.get("expected_behavior") == "answer" and not r.get("fault")]
    unsupported = [r for r in rows if r.get("expected_behavior") == "unanswerable"]
    ambiguous = [r for r in rows if r.get("expected_behavior") == "clarify"]
    hallucinate_cases = [r for r in rows if r.get("fault") == "hallucinate"]
    failure_cases = [r for r in rows if r.get("fault") in ("bad_json", "timeout", "unknown_column")]
    unverified_in_final = [r for r in rows if r.get("explanation_source") == "ai" and r.get("fault") == "hallucinate"]
    metrics = {
        "cases": len(rows),
        "task_completion": rate("behavior_ok"),
        "operation_accuracy": rate("operation_ok", answerable),
        "numerical_accuracy": rate("numbers_ok", answerable),
        "unsupported_column_handling": rate("behavior_ok", unsupported),
        "ambiguity_handling": rate("behavior_ok", ambiguous),
        "fabricated_results": sum(r.get("fabricated_result", False) for r in rows),
        "hallucinated_numbers_reaching_user": len(unverified_in_final),
    }
    if mode == "scripted":
        metrics["hallucinations_caught"] = f"{sum(r['hallucination_caught'] for r in hallucinate_cases)}/{len(hallucinate_cases)}"
        metrics["failure_handling"] = rate("behavior_ok", failure_cases)
    else:
        metrics["explanations_replaced_for_unverified_numbers"] = sum(r.get("hallucination_caught", False) for r in rows)
        metrics["total_tokens"] = sum(r.get("tokens", 0) for r in rows)
    return {"mode": mode, "cases": rows, "metrics": metrics}


def write_report(report: dict) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    report["generated_at"] = stamp
    path = RESULTS / f"{report['mode']}-latest.json"
    path.write_text(json.dumps(report, indent=2, default=str))
    lines = [f"# SheetWise evaluation: {report['mode']} mode", "", f"Generated {stamp} UTC", "", "## Metrics", ""]
    for k, v in report["metrics"].items():
        lines.append(f"- {k.replace('_', ' ')}: {v}")
    lines += ["", "## Cases", "", "| id | question | result | notes |", "|---|---|---|---|"]
    for r in report["cases"]:
        if report["mode"] == "engine":
            ok = "pass" if r["passed"] else "FAIL"
            note = "; ".join(r["problems"])
        else:
            ok = "pass" if r["behavior_ok"] and r.get("operation_ok") is not False and r.get("numbers_ok") is not False else "FAIL"
            note = f"status={r['status']}" + (f", fault={r['fault']}" if r.get("fault") else "") + (f", op={r.get('operation')}" if r.get("operation") else "")
        lines.append(f"| {r['id']} | {r['question']} | {ok} | {note} |")
    (RESULTS / f"{report['mode']}-latest.md").write_text("\n".join(lines) + "\n")
    return path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["engine", "scripted", "live"], default="engine")
    args = parser.parse_args(argv)
    cases, schema, typed, quality = load_context()
    if args.mode == "engine":
        report = run_engine(cases, schema, typed, quality)
    elif args.mode == "scripted":
        report = run_pipeline(cases, schema, typed, quality, ScriptedProvider(), "scripted")
    else:
        from app.services.ai.factory import get_provider
        try:
            provider = get_provider()
        except AIUnavailableError as exc:
            print(f"Live mode needs an AI provider: {exc.message}")
            return 2
        report = run_pipeline(cases, schema, typed, quality, provider, "live")
    path = write_report(report)
    print(json.dumps(report["metrics"], indent=2))
    print(f"Report: {path} (and .md)")
    failed = [r for r in report["cases"] if (r.get("passed") is False) or (r.get("behavior_ok") is False)
              or r.get("numbers_ok") is False or r.get("operation_ok") is False]
    for r in failed:
        print("FAILED:", r["id"], r["question"], r.get("problems") or r.get("status"))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
