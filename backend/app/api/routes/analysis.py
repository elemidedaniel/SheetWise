from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.models import User
from app.repositories import analyses as analyses_repo
from app.repositories import datasets as datasets_repo
from app.schemas.analysis import (
    AnalysisList,
    AnalysisOut,
    AnalysisSummary,
    AskRequest,
    ConversationDetail,
    ConversationOut,
    OperationResult,
    RunOperationRequest,
)
from app.schemas.operations import OPERATION_DESCRIPTIONS
from app.services.ai.factory import ai_available
from app.services.analysis import pipeline
from app.services.exports.csv_export import analysis_to_csv
from app.services.exports.pdf_export import analyses_pdf
from app.utils.files import download_name

router = APIRouter(tags=["analysis"])


@router.get("/analysis/status")
def ai_status():
    s = get_settings()
    return {"ai_enabled": ai_available(), "provider": s.ai_provider, "model": s.groq_model if ai_available() else None,
            "operations": list(OPERATION_DESCRIPTIONS)}


@router.post("/analysis/ask", response_model=AnalysisOut, status_code=status.HTTP_201_CREATED)
def ask(body: AskRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    limiter.check(f"ai:{user.id}", get_settings().rate_limit_ai_per_minute)
    dataset = datasets_repo.get_owned(db, user.id, body.dataset_id)
    sheet = datasets_repo.get_sheet(dataset, body.sheet_id)
    return pipeline.ask(db, user, dataset, sheet, body.question, body.conversation_id)


@router.post("/analysis/run", response_model=OperationResult)
def run(body: RunOperationRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Run a structured operation directly (no AI). Used by the chart builder and quick analyses."""
    dataset = datasets_repo.get_owned(db, user.id, body.dataset_id)
    sheet = datasets_repo.get_sheet(dataset, body.sheet_id)
    op, result = pipeline.run_operation(body.operation, dataset, sheet)
    analysis_id = None
    if body.save:
        analysis_id = pipeline.save_direct_analysis(db, user, dataset, sheet, op, result, body.question).id
    return OperationResult(operation=op.model_dump(exclude_none=True), result=result, analysis_id=analysis_id)


@router.get("/analyses", response_model=AnalysisList)
def list_analyses(
    dataset_id: int | None = None,
    status_filter: str | None = Query(default=None, alias="status", pattern="^(completed|clarification|unanswerable|failed)$"),
    search: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows, total = analyses_repo.list_analyses(db, user.id, dataset_id=dataset_id, status=status_filter, search=search, limit=limit, offset=offset)
    items = []
    for a in rows:
        s = AnalysisSummary.model_validate(a)
        s.answer = (a.ai_explanation or {}).get("answer") or a.error_message
        items.append(s)
    return AnalysisList(items=items, total=total)


@router.get("/analyses/{analysis_id}", response_model=AnalysisOut)
def get_analysis(analysis_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return analyses_repo.get_analysis(db, user.id, analysis_id)


@router.delete("/analyses/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_analysis(analysis_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = analyses_repo.get_analysis(db, user.id, analysis_id)
    db.delete(a)
    db.commit()
    return None


@router.get("/analyses/{analysis_id}/export.csv")
def export_csv(analysis_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = analyses_repo.get_analysis(db, user.id, analysis_id)
    if not a.computed_result:
        from app.core.errors import AppError
        raise AppError("This analysis has no computed results to export.", code="nothing_to_export")
    return Response(analysis_to_csv(a), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{download_name(a.dataset_name, f"analysis-{a.id}", "csv")}"'})


@router.get("/analyses/{analysis_id}/export.pdf")
def export_pdf(analysis_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = analyses_repo.get_analysis(db, user.id, analysis_id)
    pdf = analyses_pdf("Analysis summary", a.dataset_name, [a])
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{download_name(a.dataset_name, f"analysis-{a.id}", "pdf")}"'})


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(dataset_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return analyses_repo.list_conversations(db, user.id, dataset_id)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = analyses_repo.get_conversation(db, user.id, conversation_id)
    return ConversationDetail(
        id=conv.id, dataset_id=conv.dataset_id, title=conv.title, created_at=conv.created_at, updated_at=conv.updated_at,
        analyses=[AnalysisOut.model_validate(a) for a in conv.analyses],
    )


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = analyses_repo.get_conversation(db, user.id, conversation_id)
    db.delete(conv)
    db.commit()
    return None


@router.get("/conversations/{conversation_id}/export.pdf")
def export_conversation(conversation_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = analyses_repo.get_conversation(db, user.id, conversation_id)
    analyses = list(conv.analyses)
    name = analyses[0].dataset_name if analyses else "dataset"
    pdf = analyses_pdf(f"Analysis summary: {conv.title}", name, analyses)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{download_name(name, f"conversation-{conv.id}", "pdf")}"'})
