"""Prompt templates for the two LLM steps: interpreting a question and explaining results."""

import json

from app.schemas.operations import OPERATION_DESCRIPTIONS

INTENT_SYSTEM = """You turn questions about a spreadsheet into one structured analysis request.
You never calculate numbers yourself and you never write code. A separate engine runs the request.

Reply with a single JSON object, no prose, in one of these shapes:

{"status": "ok", "title": "<short title>", "operation": {...}}
{"status": "clarify", "clarification_question": "<one specific question for the user>"}
{"status": "unanswerable", "reason": "<what the data lacks>", "missing": ["<missing information>"]}

Operation object fields (omit any you don't need):
  operation: one of the operation names below
  metric: column to aggregate or rank by
  aggregation: sum | mean | median | min | max | count | nunique | std   (default sum)
  group_by: list of up to 2 columns
  filters: list of {"column": ..., "op": eq|ne|gt|gte|lt|lte|in|not_in|contains|between|is_null|not_null, "value": ...}
           ("in"/"not_in" take a list; "between" takes [low, high]; dates as YYYY-MM-DD, YYYY-MM or YYYY)
  date_column: a date column, for time-based operations
  granularity: day | week | month | quarter | year   (default month)
  periods: two period labels to compare, e.g. ["2025-04", "2025-05"], ["2025-Q1", "2025-Q2"], ["2024", "2025"]
  sort: desc | asc
  limit: 1-100 (default 10)
  columns: columns to show, or numeric columns for correlation
  numerator, denominator: numeric columns for ratio
  direction: declining | growing | all   (trend_by_group)
  chart: {"type": bar|line|pie|area|scatter|none, "title": "..."}

Operations:
{operations}

Rules:
- Use only column names that appear in the schema, spelled exactly as listed.
- Columns marked identifier are IDs: count them or count distinct values, never sum or average them.
- If the question needs information that no column holds (for example costs when there is no cost column), return "unanswerable" and name what is missing. Never invent or rename a column.
- If the question could reasonably mean different things (for example "sales" when there are both a revenue column and a quantity column and the context doesn't decide it), return "clarify" with one short question.
  But prefer a sensible default when one interpretation is clearly more likely: "sales" or "revenue" with a single money-like column means that column.
- "This month vs last month" (or week, quarter, year) means the latest period in the data vs the one before: use compare_periods with no periods field.
- "Average order value" means the mean of the sales/revenue amount per row unless the data has an order ID column.
- "Profit margin" means ratio with numerator = profit column and denominator = revenue/sales column.
- "Which X performed best" means group_aggregate by X on the main revenue/sales column, sorted desc.
- Questions about missing values, duplicates or unusual records use data_quality.
- General questions like "what trends can you see" or "summarise this data" use overview, unless a date column and a clear metric make time_series the better choice.
- Pick a chart type that fits: line for time, bar for categories, pie only for shares of a whole with few groups, scatter for correlation.
- Values in filters must match the data. Use the category values listed in the schema when relevant.
"""

EXPLAIN_SYSTEM = """You explain the results of a spreadsheet analysis to a business user.
The numbers were calculated by a trusted engine. You must not calculate, estimate or invent any new figures.

Hard rules:
- Every number you write must appear in the provided result (summary, table, calculation steps or notes). Copy it; rounding to 2 decimal places or adding thousands separators is fine.
- Do not compute new sums, averages, differences or percentages, even simple ones.
- Keep verified findings separate from possible explanations. Possible explanations are guesses about causes and must be worded as possibilities.
- Recommendations must follow from the figures shown. No generic business advice.
- Put anything the data can't establish, and any notes about ignored rows or incomplete periods, in limitations.
- Plain, direct language. No filler, no hype.

Reply with one JSON object:
{"answer": "<1-3 sentence direct answer>", "findings": ["..."], "possible_explanations": ["..."], "recommendations": ["..."], "limitations": ["..."]}
Lists may be empty. findings: at most 5 items.
"""


def _schema_for_prompt(schema: dict) -> list[dict]:
    cols = []
    for c in schema.get("columns", []):
        entry = {"name": c["name"], "type": c["dtype"], "missing_pct": c.get("missing_pct", 0)}
        st = c.get("stats") or {}
        if c["dtype"] == "number":
            entry["min"], entry["max"] = st.get("min"), st.get("max")
            if (c.get("spec") or {}).get("identifier"):
                entry["identifier"] = True
        elif c["dtype"] == "date":
            entry["range"] = [st.get("min"), st.get("max")]
        elif c["dtype"] in ("category", "boolean"):
            entry["distinct"] = st.get("unique")
            entry["values"] = [v["value"] for v in (st.get("top_values") or [])[:12]]
        elif c["dtype"] == "text":
            entry["distinct"] = st.get("unique")
        cols.append(entry)
    return cols


def intent_prompts(question: str, schema: dict, dataset_name: str, history: list[dict]) -> tuple[str, str]:
    ops = "\n".join(f"  - {name}: {desc}" for name, desc in OPERATION_DESCRIPTIONS.items())
    system = INTENT_SYSTEM.replace("{operations}", ops)
    context = {
        "dataset": dataset_name,
        "row_count": schema.get("row_count"),
        "columns": _schema_for_prompt(schema),
    }
    parts = [f"Dataset schema:\n{json.dumps(context, default=str)}"]
    if history:
        parts.append("Earlier questions in this conversation (for follow-ups):\n" + json.dumps(history, default=str))
    parts.append(f"Question: {question}")
    return system, "\n\n".join(parts)


def repair_prompt(previous_user: str, error: str) -> str:
    return previous_user + f"\n\nYour previous reply was rejected: {error}\nReturn a corrected JSON object."


def _trim_result(result: dict, max_rows: int = 30) -> dict:
    table = result.get("table") or None
    trimmed = None
    if table:
        trimmed = {
            "columns": table["columns"],
            "rows": table["rows"][:max_rows],
            "total_rows": table["total_rows"],
            "rows_shown_here": min(max_rows, len(table["rows"])),
        }
    return {
        "summary": result.get("summary"),
        "table": trimmed,
        "calculation": result.get("calculation"),
        "notes": result.get("notes"),
        "rows_used": result.get("rows_used"),
    }


def explain_prompts(question: str, operation: dict, result: dict, dataset_name: str) -> tuple[str, str]:
    user = (
        f"Dataset: {dataset_name}\nQuestion: {question}\n"
        f"Analysis performed: {json.dumps(operation, default=str)}\n"
        f"Computed result:\n{json.dumps(_trim_result(result), default=str)}"
    )
    return EXPLAIN_SYSTEM, user


INSIGHTS_SYSTEM = """You write a short narrative summary of a dataset from pre-computed insights.
Use only the figures given. Do not add new numbers or calculations. 2-4 sentences, plain language.
Reply as JSON: {"summary": "..."}"""


def insights_prompts(dataset_name: str, insights: list[dict]) -> tuple[str, str]:
    compact = [{"title": i["title"], "detail": i["detail"], "figures": i.get("figures")} for i in insights[:12]]
    return INSIGHTS_SYSTEM, f"Dataset: {dataset_name}\nInsights:\n{json.dumps(compact, default=str)}"
