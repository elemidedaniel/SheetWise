"""Question -> structured operation -> verified result -> explanation.

    1. Build dataset context (schema only, plus a few category values).
    2. LLM interprets the question into an IntentResponse (JSON, Pydantic-validated).
    3. The operation is validated against the real columns (validator.py).
    4. Pandas executes it (executor.py). These are the only numbers we trust.
    5. LLM explains the computed result.
    6. Every number in the explanation is checked against the result (verifier.py).
       If any can't be traced, the deterministic explanation is used instead.
"""

import logging
import time

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.errors import AIUnavailableError, AnalysisError
from app.models import Analysis, Conversation, Dataset, DatasetSheet, User, utcnow
from app.repositories import analyses as analyses_repo
from app.schemas.operations import AnalysisOperation, Explanation, IntentResponse
from app.services.ai import prompts
from app.services.ai.base import AIResponseError
from app.services.ai.factory import estimate_cost, get_provider
from app.services.analysis.describer import describe
from app.services.analysis.executor import execute
from app.services.analysis.validator import ColumnNotFound, validate_operation
from app.services.analysis.verifier import verify_explanation
from app.services.spreadsheet.loader import load_typed
from app.services.spreadsheet.profiler import column_types

logger = logging.getLogger("sheetwise.analysis")
MAX_INTENT_ATTEMPTS = 2


class Usage:
    def __init__(self):
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.model = None

    def add(self, resp) -> None:
        self.prompt_tokens += resp.prompt_tokens
        self.completion_tokens += resp.completion_tokens
        self.model = resp.model


def run_operation(op: AnalysisOperation, dataset: Dataset, sheet: DatasetSheet) -> tuple[AnalysisOperation, dict]:
    """Validate and execute an operation without any LLM involvement."""
    validated = validate_operation(op, sheet.schema_metadata)
    df = load_typed(dataset, sheet)
    result = execute(validated, df, column_types(sheet.schema_metadata), quality_report=sheet.quality_report,
                     identifiers=sheet.schema_metadata.get("identifier_columns"))
    return validated, result


def _interpret(provider, question: str, sheet: DatasetSheet, dataset: Dataset, history: list[dict], usage: Usage):
    system, user = prompts.intent_prompts(question, sheet.schema_metadata, dataset.name, history)
    last_error: Exception | None = None
    for attempt in range(MAX_INTENT_ATTEMPTS):
        try:
            resp = provider.complete_json(system, user, temperature=0.0, max_tokens=1200)
        except AIResponseError as exc:
            last_error = exc
            user = prompts.repair_prompt(user, "the reply was not a valid JSON object")
            continue
        usage.add(resp)
        try:
            intent = IntentResponse.model_validate(resp.content)
        except ValidationError as exc:
            last_error = exc
            first = exc.errors()[0]
            user = prompts.repair_prompt(user, f"{'.'.join(map(str, first.get('loc', [])))}: {first.get('msg')}")
            continue
        if intent.status != "ok":
            return intent, None
        try:
            validated = validate_operation(intent.operation, sheet.schema_metadata)
            return intent, validated
        except ColumnNotFound as exc:
            last_error = exc
            available = ", ".join(exc.details.get("available_columns", [])) if exc.details else ""
            user = prompts.repair_prompt(user, f"{exc.message} Available columns: {available}. If none fits, reply with status 'unanswerable'.")
        except AnalysisError as exc:
            last_error = exc
            user = prompts.repair_prompt(user, exc.message)
    return None, last_error


def _explain(provider, question, op_dict, result, dataset_name, usage: Usage) -> tuple[dict, str, list[str]]:
    system, user = prompts.explain_prompts(question, op_dict, result, dataset_name)
    try:
        resp = provider.complete_json(system, user, temperature=0.1, max_tokens=900)
        usage.add(resp)
        expl = Explanation.model_validate(resp.content)
    except (AIResponseError, ValidationError):
        fallback = describe(op_dict, result)
        return fallback, "template", ["The AI explanation couldn't be read, so a standard summary of the computed figures is shown."]
    except AIUnavailableError:
        fallback = describe(op_dict, result)
        return fallback, "template", ["The AI explanation service was unavailable, so a standard summary of the computed figures is shown."]
    data = expl.model_dump()
    texts = [data["answer"], *data["findings"], *data["possible_explanations"], *data["recommendations"], *data["limitations"]]
    unverified = verify_explanation(texts, result, question, op_dict)
    if unverified:
        logger.info("Explanation rejected: %d unverified figures", len(unverified))
        fallback = describe(op_dict, result)
        shown = ", ".join(unverified[:5])
        return fallback, "template", [
            f"The AI's wording mentioned figures that aren't in the computed result ({shown}), so it was replaced with a standard summary."
        ]
    # Make sure engine notes are always visible, even if the model left them out.
    for note in result.get("notes") or []:
        if note not in data["limitations"]:
            data["limitations"].append(note)
    return data, "ai", []


def get_or_create_conversation(db: Session, user: User, dataset: Dataset, conversation_id: int | None, question: str) -> Conversation:
    if conversation_id is not None:
        conv = analyses_repo.get_conversation(db, user.id, conversation_id)
        if conv.dataset_id != dataset.id:
            raise AnalysisError("This conversation belongs to a different dataset.", code="conversation_mismatch")
        return conv
    title = question if len(question) <= 80 else question[:77] + "..."
    conv = Conversation(user_id=user.id, dataset_id=dataset.id, title=title)
    db.add(conv)
    db.flush()
    return conv


def analyze(provider, question: str, *, schema: dict, quality_report: dict, load_df, dataset_name: str,
            history: list[dict] | None = None) -> dict:
    """Run the full question pipeline without touching the database.

    Returns a dict with: status, operation, result, explanation, explanation_source,
    error_message, usage (Usage), title.
    """
    usage = Usage()
    out = {"status": "failed", "operation": None, "result": None, "explanation": None,
           "explanation_source": None, "error_message": None, "usage": usage, "title": None}
    fake_sheet = type("SheetCtx", (), {"schema_metadata": schema})()
    fake_ds = type("DsCtx", (), {"name": dataset_name})()
    intent, outcome = _interpret(provider, question, fake_sheet, fake_ds, history or [], usage)

    empty = {"findings": [], "possible_explanations": [], "recommendations": [], "limitations": []}
    if intent is None:
        err = outcome
        if isinstance(err, ColumnNotFound):
            out["status"] = "unanswerable"
            out["explanation"] = {**empty, "answer": f"{err.message} This question can't be answered from the columns in this dataset.",
                                  "limitations": ["Available columns: " + ", ".join((err.details or {}).get("available_columns", []))]}
        else:
            out["error_message"] = (
                err.message if isinstance(err, AnalysisError)
                else "The question couldn't be turned into a valid analysis. Try rephrasing it with column names from your data."
            )
        return out
    out["title"] = intent.title
    if intent.status == "clarify":
        out["status"] = "clarification"
        out["explanation"] = {**empty, "answer": intent.clarification_question}
        return out
    if intent.status == "unanswerable":
        out["status"] = "unanswerable"
        out["explanation"] = {**empty, "answer": intent.reason,
                              "limitations": [f"Missing from the data: {', '.join(intent.missing)}"] if intent.missing else []}
        return out

    op = outcome
    op_dict = op.model_dump(exclude_none=True)
    out["operation"] = op_dict
    try:
        result = execute(op, load_df(), column_types(schema), quality_report=quality_report,
                         identifiers=schema.get("identifier_columns"))
    except AnalysisError as exc:
        out["error_message"] = exc.message
        return out
    result["title"] = intent.title
    out["result"] = result
    explanation, source, extra_notes = _explain(provider, question, op_dict, result, dataset_name, usage)
    explanation["limitations"] = list(explanation.get("limitations") or []) + extra_notes
    out.update(status="completed", explanation=explanation, explanation_source=source)
    return out


def ask(db: Session, user: User, dataset: Dataset, sheet: DatasetSheet, question: str, conversation_id: int | None) -> Analysis:
    provider = get_provider()  # raises AIUnavailableError when not configured
    conv = get_or_create_conversation(db, user, dataset, conversation_id, question)
    history = [
        {"question": a.question, "operation": a.structured_operation}
        for a in analyses_repo.recent_turns(db, conv.id) if a.structured_operation
    ]
    started = time.monotonic()
    try:
        out = analyze(provider, question, schema=sheet.schema_metadata, quality_report=sheet.quality_report,
                      load_df=lambda: load_typed(dataset, sheet), dataset_name=dataset.name, history=history)
    except AIUnavailableError:
        db.rollback()
        raise

    usage: Usage = out["usage"]
    analysis = Analysis(
        user_id=user.id, dataset_id=dataset.id, conversation_id=conv.id, dataset_name=dataset.name,
        sheet_name=sheet.sheet_name, question=question,
        structured_operation=out["operation"], computed_result=out["result"], ai_explanation=out["explanation"],
        explanation_source=out["explanation_source"], execution_status=out["status"], error_message=out["error_message"],
        model=usage.model, prompt_tokens=usage.prompt_tokens, completion_tokens=usage.completion_tokens,
        estimated_cost_usd=estimate_cost(usage.prompt_tokens, usage.completion_tokens),
        latency_ms=int((time.monotonic() - started) * 1000),
    )
    conv.updated_at = utcnow()
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    logger.info(
        "analysis id=%s status=%s op=%s tokens=%d/%d latency=%dms",
        analysis.id, analysis.execution_status,
        (analysis.structured_operation or {}).get("operation"), analysis.prompt_tokens, analysis.completion_tokens, analysis.latency_ms,
    )
    return analysis


def save_direct_analysis(db: Session, user: User, dataset: Dataset, sheet: DatasetSheet, op: AnalysisOperation,
                         result: dict, question: str | None) -> Analysis:
    op_dict = op.model_dump(exclude_none=True)
    analysis = Analysis(
        user_id=user.id, dataset_id=dataset.id, dataset_name=dataset.name, sheet_name=sheet.sheet_name,
        question=question or f"{op.operation.replace('_', ' ').capitalize()} (built manually)",
        structured_operation=op_dict, computed_result=result, ai_explanation=describe(op_dict, result),
        explanation_source="template", execution_status="completed",
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis
