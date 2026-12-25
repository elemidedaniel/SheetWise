from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import Analysis, Dataset, User
from app.repositories import analyses as analyses_repo
from app.repositories import datasets as datasets_repo
from app.schemas.common import ensure_utc
from app.schemas.dataset import DatasetOut
from app.services.ai.factory import ai_available

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("")
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    datasets, total_datasets = datasets_repo.list_for_user(db, user.id, limit=5)
    recent, _ = analyses_repo.list_analyses(db, user.id, limit=6)
    total_rows = db.scalar(select(func.coalesce(func.sum(Dataset.row_count), 0)).where(Dataset.user_id == user.id)) or 0
    questions = db.scalar(select(func.count(Analysis.id)).where(Analysis.user_id == user.id)) or 0
    return {
        "user": {"full_name": user.full_name, "email": user.email},
        "stats": {
            "datasets": total_datasets or 0,
            "analyses": analyses_repo.count_analyses(db, user.id),
            "questions_asked": questions,
            "saved_charts": analyses_repo.count_charts(db, user.id),
            "rows_analyzed": int(total_rows),
        },
        "recent_datasets": [DatasetOut.model_validate(d).model_dump(mode="json") for d in datasets],
        "recent_analyses": [
            {
                "id": a.id, "question": a.question, "dataset_id": a.dataset_id, "dataset_name": a.dataset_name,
                "status": a.execution_status, "created_at": ensure_utc(a.created_at).isoformat(),
                "answer": (a.ai_explanation or {}).get("answer") or a.error_message,
                "conversation_id": a.conversation_id,
            }
            for a in recent
        ],
        "ai_enabled": ai_available(),
    }
