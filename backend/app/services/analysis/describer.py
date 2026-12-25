"""Deterministic explanations built only from computed results.

Used when the AI explanation fails verification, and as the explanation for
analyses run without the LLM (chart builder, direct operations).
"""

from app.services.analysis.executor import fmt


def _pct(v) -> str:
    return "n/a" if v is None else f"{v:,.2f}%"


def describe(op: dict, result: dict) -> dict:
    s = result.get("summary") or {}
    kind = op.get("operation")
    findings = [f"{k}: {fmt(v) if not isinstance(v, str) else v}" for k, v in s.items()]
    answer = None

    if kind in ("row_count",):
        answer = f"There are {fmt(s.get('Rows'))} matching rows."
    elif kind == "summary_stat":
        key = next(iter(s), None)
        if key:
            answer = f"The {key[0].lower() + key[1:]} is {fmt(s[key])}, based on {fmt(s.get('Rows used'))} rows."
    elif kind in ("group_aggregate", "top_n") and op.get("group_by"):
        top_key = next((k for k in s if k.endswith("group")), None)
        if top_key:
            name = s[top_key]
            value_key = next((k for k in s if k.endswith(f"({name})")), None)
            answer = f"{name} has the {'lowest' if op.get('sort') == 'asc' else 'highest'} value at {fmt(s.get(value_key))}"
            share_key = next((k for k in s if k.startswith("Share of total")), None)
            if share_key:
                answer += f", {_pct(s[share_key])} of the total"
            answer += f". There are {fmt(s.get('Groups'))} groups in total."
    elif kind == "top_n":
        key = next(iter(s), None)
        if key:
            answer = f"The {key[0].lower() + key[1:]} is {fmt(s[key])} (spreadsheet row {s.get('Spreadsheet row')})."
    elif kind == "filter_rows":
        answer = f"{fmt(s.get('Matching rows'))} of {fmt(s.get('Rows in dataset'))} rows match."
    elif kind == "time_series":
        first = next((k for k in s if k.startswith("First period")), None)
        last = next((k for k in s if k.startswith("Last period")), None)
        if first and last:
            answer = f"The value went from {fmt(s[first])} in the {first[0].lower() + first[1:]} to {fmt(s[last])} in the {last[0].lower() + last[1:]}"
            if s.get("Change from first to last period (%)") is not None:
                answer += f", a change of {_pct(s['Change from first to last period (%)'])}"
            answer += "."
    elif kind in ("compare_periods", "trend_by_group"):
        keys = [k for k in s if k not in ("Change", "Change (%)", "Groups", "Groups compared")]
        if len(keys) >= 2:
            answer = f"{keys[0]}: {fmt(s[keys[0]])}. {keys[1]}: {fmt(s[keys[1]])}. Change: {fmt(s.get('Change'))} ({_pct(s.get('Change (%)'))})."
        if "Groups that declined" in s:
            answer = (answer or "") + f" {fmt(s['Groups that declined'])} of {fmt(s.get('Groups compared'))} groups declined."
        if "Groups that grew" in s:
            answer = (answer or "") + f" {fmt(s['Groups that grew'])} of {fmt(s.get('Groups compared'))} groups grew."
    elif kind == "distribution":
        if "Median" in s:
            answer = f"Values range from {fmt(s.get('Minimum'))} to {fmt(s.get('Maximum'))}, with a median of {fmt(s.get('Median'))} and a mean of {fmt(s.get('Mean'))}."
        elif "Most common" in s:
            answer = f"The most common value is {s['Most common']}, out of {fmt(s.get('Distinct values'))} distinct values."
    elif kind == "correlation":
        key = next((k for k in s if k.startswith("Correlation")), None)
        if key:
            answer = f"The {key[0].lower() + key[1:]} is {fmt(s[key])}, which is {s.get('Strength')}."
    elif kind == "ratio":
        answer = f"The overall ratio is {_pct(s.get('Overall ratio (%)'))}."
        hi = next((k for k in s if "ratio (" in k and k != "Overall ratio (%)"), None)
        if hi:
            answer += f" {hi.replace(' (%)', '')}: {_pct(s[hi])}."
    elif kind == "data_quality":
        answer = (
            f"The dataset has {fmt(s.get('Missing cells'))} missing cells ({_pct(s.get('Missing cells (%)'))}) and "
            f"{fmt(s.get('Duplicate rows'))} duplicate rows, with {fmt(s.get('Issues found'))} issues flagged in total."
        )
    elif kind == "overview":
        answer = f"The dataset has {fmt(s.get('Rows'))} rows and {fmt(s.get('Columns'))} columns, {fmt(s.get('Numeric columns'))} of them numeric."

    if not answer:
        answer = "Here are the calculated results." if s else "The calculation returned no results."
    return {
        "answer": answer,
        "findings": findings[:8],
        "possible_explanations": [],
        "recommendations": [],
        "limitations": list(result.get("notes") or []),
    }
