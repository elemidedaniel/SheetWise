"""Automatic insights. Every insight is computed by the analysis executor, so its
figures are the same verified numbers the analysis workspace would produce.
An optional AI narrative summarises them, and is dropped if it adds figures.
"""

import logging
import re

import pandas as pd

from app.core.errors import AIUnavailableError, AnalysisError
from app.schemas.operations import AnalysisOperation
from app.services.ai import prompts
from app.services.ai.base import AIResponseError
from app.services.ai.factory import ai_available, get_provider
from app.services.analysis.executor import execute, fmt
from app.services.analysis.verifier import verify_explanation
from app.services.spreadsheet.profiler import column_types

logger = logging.getLogger("sheetwise.insights")

# Checked in order: the first hint that matches a column name wins.
MONEY_HINTS = [re.compile(p, re.I) for p in (r"revenue", r"sales", r"turnover", r"income", r"amount", r"total", r"value", r"price")]
PROFIT_HINT = re.compile(r"profit|margin|earning", re.I)
ID_HINT = re.compile(r"(^|_|\s)(id|code|number|no|sku|email|phone)($|_|\s)", re.I)


def _pick_metric(schema: dict) -> str | None:
    nums = [c for c in schema["columns"] if c["dtype"] == "number" and not ID_HINT.search(c["name"])]
    if not nums:
        return None
    for hint in MONEY_HINTS:
        for c in nums:
            if hint.search(c["name"]) and not PROFIT_HINT.search(c["name"]):
                return c["name"]
    return max(nums, key=lambda c: abs((c.get("stats") or {}).get("sum") or 0))["name"]


def _dimensions(schema: dict) -> list[str]:
    dims = []
    for c in schema["columns"]:
        uniq = (c.get("stats") or {}).get("unique") or c.get("unique") or 0
        if c["dtype"] == "category" and 2 <= uniq <= 60 and not ID_HINT.search(c["name"]):
            dims.append((uniq, c["name"]))
    dims.sort()
    return [d[1] for d in dims]


def _granularity(schema: dict, date_col: str) -> str:
    col = next(c for c in schema["columns"] if c["name"] == date_col)
    span = (col.get("stats") or {}).get("span_days") or 0
    if span > 365 * 4:
        return "quarter"
    if span > 75:
        return "month"
    if span > 21:
        return "week"
    return "day"


def _run(op_kwargs: dict, df, types, quality=None) -> dict | None:
    try:
        return execute(AnalysisOperation(**op_kwargs), df, types, quality_report=quality)
    except (AnalysisError, ValueError) as exc:
        logger.debug("Insight skipped: %s", exc)
        return None


def generate_insights(schema: dict, quality_report: dict, df: pd.DataFrame, dataset_name: str) -> dict:
    types = column_types(schema)
    insights: list[dict] = []
    recs: list[dict] = []
    metric = _pick_metric(schema)
    dims = _dimensions(schema)
    date_col = (schema.get("date_columns") or [None])[0]
    profit = next((c["name"] for c in schema["columns"] if c["dtype"] == "number" and PROFIT_HINT.search(c["name"])), None)

    def add(category, title, detail, figures=None, columns=None, period=None):
        insights.append({"id": f"i{len(insights) + 1}", "category": category, "title": title, "detail": detail,
                         "figures": figures or {}, "columns": columns or [], "period": period})

    # 1. Overview
    figs = {"Rows": len(df), "Columns": len(df.columns)}
    detail = f"{len(df):,} rows and {len(df.columns)} columns."
    if metric:
        total = float(df[metric].sum())
        figs[f"Total {metric}"] = round(total, 2)
        detail += f" Total {metric} is {fmt(total)}."
    period = None
    if date_col and df[date_col].notna().any():
        lo, hi = df[date_col].min(), df[date_col].max()
        period = f"{lo:%Y-%m-%d} to {hi:%Y-%m-%d}"
        detail += f" Records run from {lo:%Y-%m-%d} to {hi:%Y-%m-%d}."
    add("summary", "Dataset at a glance", detail, figs, [metric] if metric else [], period)

    # 2. Performance by dimension
    if metric:
        for dim in dims[:3]:
            res = _run({"operation": "group_aggregate", "group_by": [dim], "metric": metric, "aggregation": "sum", "limit": 100}, df, types)
            if not res or not res.get("table") or res["summary"].get("Groups", 0) < 2:
                continue
            rows = res["table"]["rows"]
            cols = res["table"]["columns"]
            share_i = cols.index("share of total (%)") if "share of total (%)" in cols else None
            top, bottom = rows[0], rows[-1]
            figures = {f"{top[0]} ({metric})": top[1], f"{bottom[0]} ({metric})": bottom[1], f"Number of {dim} values": res["summary"]["Groups"]}
            text = f"{top[0]} leads with {fmt(top[1])}"
            if share_i is not None:
                figures[f"{top[0]} share (%)"] = top[share_i]
                text += f" ({top[share_i]}% of the total)"
            text += f". {bottom[0]} is lowest with {fmt(bottom[1])}."
            add("performance", f"{metric} by {dim}", text, figures, [dim, metric])
            if share_i is not None and top[share_i] and top[share_i] >= 40 and res["summary"]["Groups"] >= 3:
                recs.append({"title": f"{metric} depends heavily on one {dim}",
                             "detail": f"{top[0]} accounts for {top[share_i]}% of {metric}. A drop there would move the total far more than any other {dim}.",
                             "figures": {f"{top[0]} share (%)": top[share_i]}})

    # 3. Trend over time
    if metric and date_col:
        gran = _granularity(schema, date_col)
        res = _run({"operation": "time_series", "date_column": date_col, "granularity": gran, "metric": metric, "aggregation": "sum"}, df, types)
        if res and res["summary"].get("Periods", 0) >= 3:
            s = res["summary"]
            first_k = next((k for k in s if k.startswith("First period")), None)
            last_k = next((k for k in s if k.startswith("Last period")), None)
            hi_k = next((k for k in s if k.startswith("Highest period")), None)
            lo_k = next((k for k in s if k.startswith("Lowest period")), None)
            slope_k = next((k for k in s if k.startswith("Average change")), None)
            direction = "upward" if s.get(slope_k, 0) > 0 else "downward" if s.get(slope_k, 0) < 0 else "flat"
            text = (f"Across {s['Periods']} {gran}s, {metric} shows a {direction} trend "
                    f"(trend line: {fmt(s.get(slope_k))} per {gran}). "
                    f"The {hi_k[0].lower() + hi_k[1:]} reached {fmt(s[hi_k])}; the {lo_k[0].lower() + lo_k[1:]} was {fmt(s[lo_k])}.")
            partial = next((n for n in res["notes"] if "may be incomplete" in n), None)
            if partial:
                text += " " + partial
            add("trend", f"{metric} over time", text,
                {k: s[k] for k in (first_k, last_k, hi_k, lo_k, slope_k) if k}, [date_col, metric])

            cmp = _run({"operation": "compare_periods", "date_column": date_col, "granularity": gran, "metric": metric, "aggregation": "sum"}, df, types)
            if cmp and cmp["summary"].get("Change (%)") is not None:
                cs = cmp["summary"]
                keys = [k for k in cs if k not in ("Change", "Change (%)")]
                text = f"{keys[0]}: {fmt(cs[keys[0]])}. {keys[1]}: {fmt(cs[keys[1]])} ({cs['Change (%)']:+.2f}%)."
                partial = next((n for n in cmp["notes"] if "may be incomplete" in n), None)
                if partial:
                    text += " " + partial
                add("trend", f"Latest {gran} compared with the one before", text, cs, [date_col, metric])

            if dims:
                tr = _run({"operation": "trend_by_group", "date_column": date_col, "granularity": gran, "metric": metric,
                           "aggregation": "sum", "group_by": [dims[-1] if len(dims) > 1 else dims[0]], "direction": "declining", "limit": 5}, df, types)
                if tr and tr.get("table") and tr["table"]["rows"]:
                    dim = tr["table"]["columns"][0]
                    names = [str(r[0]) for r in tr["table"]["rows"][:3]]
                    changes = {f"{r[0]} change": r[3] for r in tr["table"]["rows"][:3]}
                    n_decl = tr["summary"].get("Groups that declined")
                    total_g = tr["summary"].get("Groups compared")
                    add("pattern", f"{dim} values with falling {metric}",
                        f"{n_decl} of {total_g} {dim} values had lower {metric} in the latest {gran} than the one before. Largest drops: {', '.join(names)}.",
                        {**changes, "Declined": n_decl, "Compared": total_g}, [dim, metric])
                    first = tr["table"]["rows"][0]
                    recs.append({"title": f"Look into {first[0]}",
                                 "detail": f"{first[0]} had the largest fall in {metric} between the last two {gran}s ({fmt(first[3])}).",
                                 "figures": {f"{first[0]} change": first[3]}})

    # 4. Margin
    if metric and profit and profit != metric:
        res = _run({"operation": "ratio", "numerator": profit, "denominator": metric, "group_by": [dims[0]] if dims else [], "sort": "asc", "limit": 50}, df, types)
        if res and res["summary"].get("Overall ratio (%)") is not None:
            s = res["summary"]
            overall = s["Overall ratio (%)"]
            text = f"Overall {profit} is {overall}% of {metric}."
            figures = {"Overall margin (%)": overall}
            low_k = next((k for k in s if k.startswith("Lowest ratio")), None)
            if low_k:
                text += f" {low_k.replace(' (%)', '')}: {s[low_k]}%."
                figures[low_k] = s[low_k]
                low_name = low_k[low_k.find("(") + 1: low_k.find(")")]
                if s[low_k] < overall:
                    recs.append({"title": f"Margin is lowest in {low_name}",
                                 "detail": f"{low_name} keeps {s[low_k]}% of {metric} as {profit}, against {overall}% overall. Check pricing, discounts or costs there.",
                                 "figures": {low_k: s[low_k], "Overall margin (%)": overall}})
            add("performance", f"{profit} as a share of {metric}", text, figures, [profit, metric])

    # 5. Unusual values
    if metric:
        q = next((i for i in quality_report.get("issues", []) if i["type"] == "outliers" and i["column"] == metric), None)
        if q:
            ex = q["examples"][0] if q["examples"] else None
            text = (f"{q['count']} rows have {metric} outside the usual range. The most extreme is {fmt(ex['value'])} "
                    f"in spreadsheet row {ex['row']}. They may be valid, but they pull averages up or down.") if ex else q["description"]
            add("pattern", f"Unusual {metric} values", text, {"Unusual rows": q["count"]}, [metric])

    # 6. Correlation
    nums = [c for c in schema.get("numeric_columns", []) if not ID_HINT.search(c)][:8]
    if len(nums) >= 2:
        res = _run({"operation": "correlation", "columns": nums}, df, types)
        if res and res.get("table") and res["table"]["rows"]:
            a, b, r, strength, n = res["table"]["rows"][0]
            if r is not None and abs(r) >= 0.5:
                add("pattern", f"{a} and {b} move together",
                    f"Correlation of {r:.2f} ({strength}) across {n:,} rows. This shows association, not cause.",
                    {"Correlation": round(r, 2), "Rows": n}, [a, b])

    # 7. Data quality
    qs = quality_report.get("summary", {})
    issues = quality_report.get("issues", [])
    serious = [i for i in issues if i["severity"] in ("high", "medium")]
    add("quality", "Data quality",
        f"Quality score {qs.get('score')}/100: {qs.get('missing_cells', 0):,} missing cells and {qs.get('duplicate_rows', 0):,} duplicate rows. "
        + (f"{len(serious)} issue(s) need attention, starting with: {serious[0]['title']}." if serious else "No serious issues found."),
        {"Quality score": qs.get("score"), "Missing cells": qs.get("missing_cells"), "Duplicate rows": qs.get("duplicate_rows")})
    if qs.get("duplicate_rows"):
        recs.append({"title": "Remove duplicate rows before reporting totals",
                     "detail": f"{qs['duplicate_rows']:,} rows are exact copies. They inflate sums and counts. Use the quality report to remove them in a cleaned copy.",
                     "figures": {"Duplicate rows": qs["duplicate_rows"]}})
    incon = next((i for i in issues if i["type"] == "inconsistent_categories"), None)
    if incon:
        recs.append({"title": f"Merge inconsistent labels in '{incon['column']}'",
                     "detail": f"{incon['description']} Merging them gives correct group totals.", "figures": {}})

    for r in recs:
        add("recommendation", r["title"], r["detail"], r["figures"])

    narrative = None
    if ai_available():
        narrative = _narrative(dataset_name, insights)
    return {"insights": insights, "narrative": narrative, "metric": metric, "date_column": date_col, "dimensions": dims}


def _narrative(dataset_name: str, insights: list[dict]) -> str | None:
    try:
        provider = get_provider()
        system, user = prompts.insights_prompts(dataset_name, insights)
        resp = provider.complete_json(system, user, temperature=0.2, max_tokens=500)
        text = str(resp.content.get("summary") or "").strip()
    except (AIUnavailableError, AIResponseError, AttributeError):
        return None
    if not text:
        return None
    reference = {"summary": {}, "table": None, "calculation": [i["detail"] for i in insights], "notes": [i["title"] for i in insights]}
    for i in insights:
        reference["summary"].update(i.get("figures") or {})
    if verify_explanation([text], reference):
        logger.info("Insight narrative dropped: unverified figures")
        return None
    return text
