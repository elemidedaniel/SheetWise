from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Analysis, Conversation, SavedChart


def list_analyses(
    db: Session, user_id: int, *, dataset_id: int | None = None, status: str | None = None,
    search: str | None = None, limit: int = 50, offset: int = 0,
):
    stmt = select(Analysis).where(Analysis.user_id == user_id)
    if dataset_id is not None:
        stmt = stmt.where(Analysis.dataset_id == dataset_id)
    if status:
        stmt = stmt.where(Analysis.execution_status == status)
    if search:
        stmt = stmt.where(func.lower(Analysis.question).like(f"%{search.lower()}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Analysis.created_at.desc(), Analysis.id.desc()).limit(limit).offset(offset)).all()
    return rows, total


def get_analysis(db: Session, user_id: int, analysis_id: int) -> Analysis:
    item = db.scalar(select(Analysis).where(Analysis.id == analysis_id, Analysis.user_id == user_id))
    if item is None:
        raise NotFoundError("Analysis not found.")
    return item


def count_analyses(db: Session, user_id: int) -> int:
    return db.scalar(
        select(func.count(Analysis.id)).where(Analysis.user_id == user_id, Analysis.execution_status == "completed")
    ) or 0


def get_conversation(db: Session, user_id: int, conversation_id: int) -> Conversation:
    conv = db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user_id))
    if conv is None:
        raise NotFoundError("Conversation not found.")
    return conv


def list_conversations(db: Session, user_id: int, dataset_id: int | None = None, limit: int = 50):
    stmt = select(Conversation).where(Conversation.user_id == user_id)
    if dataset_id is not None:
        stmt = stmt.where(Conversation.dataset_id == dataset_id)
    return db.scalars(stmt.order_by(Conversation.updated_at.desc()).limit(limit)).all()


def recent_turns(db: Session, conversation_id: int, limit: int = 3) -> list[Analysis]:
    rows = db.scalars(
        select(Analysis)
        .where(Analysis.conversation_id == conversation_id)
        .order_by(Analysis.created_at.desc(), Analysis.id.desc())
        .limit(limit)
    ).all()
    return list(reversed(rows))


def list_charts(db: Session, user_id: int, dataset_id: int | None = None):
    stmt = select(SavedChart).where(SavedChart.user_id == user_id)
    if dataset_id is not None:
        stmt = stmt.where(SavedChart.dataset_id == dataset_id)
    return db.scalars(stmt.order_by(SavedChart.created_at.desc())).all()


def get_chart(db: Session, user_id: int, chart_id: int) -> SavedChart:
    chart = db.scalar(select(SavedChart).where(SavedChart.id == chart_id, SavedChart.user_id == user_id))
    if chart is None:
        raise NotFoundError("Chart not found.")
    return chart


def count_charts(db: Session, user_id: int) -> int:
    return db.scalar(select(func.count(SavedChart.id)).where(SavedChart.user_id == user_id)) or 0
