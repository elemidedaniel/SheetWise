"""Runs the deterministic and scripted evaluations as part of the test suite.
The live (Groq) evaluation is separate: python -m evals.run_evals --mode live
"""

from evals.run_evals import ScriptedProvider, load_context, run_engine, run_pipeline


def test_engine_matches_independent_answers():
    cases, schema, typed, quality = load_context()
    assert len(cases) >= 30
    report = run_engine(cases, schema, typed, quality)
    failures = [c for c in report["cases"] if not c["passed"]]
    assert not failures, failures


def test_scripted_pipeline_guardrails():
    cases, schema, typed, quality = load_context()
    report = run_pipeline(cases, schema, typed, quality, ScriptedProvider(), "scripted")
    m = report["metrics"]
    assert m["task_completion"] == 1.0
    assert m["fabricated_results"] == 0
    assert m["hallucinated_numbers_reaching_user"] == 0
    assert m["hallucinations_caught"] == "3/3"
