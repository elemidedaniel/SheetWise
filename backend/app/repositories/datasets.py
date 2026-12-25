"""Dataset queries. Every lookup is scoped to the owner, so one user can never load another's data."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import NotFoundError
from app.models import Dataset, DatasetSheet


def list_for_user(db: Session, user_id: int, *, search: str | None = None, limit: int = 100, offset: int = 0):
    stmt = select(Dataset).where(Dataset.user_id == user_id)
    if search:
        like = f"%{search.lower()}%"
        stmt = stmt.where(or_(func.lower(Dataset.name).like(like), func.lower(Dataset.original_filename).like(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(
        stmt.options(selectinload(Dataset.sheets)).order_by(Dataset.created_at.desc()).limit(limit).offset(offset)
    ).all()
    return rows, total


def get_owned(db: Session, user_id: int, dataset_id: int) -> Dataset:
    dataset = db.scalar(
        select(Dataset)
        .options(selectinload(Dataset.sheets))
        .where(Dataset.id == dataset_id, Dataset.user_id == user_id)
    )
    if dataset is None:
        raise NotFoundError("Dataset not found.")
    return dataset


def get_sheet(dataset: Dataset, sheet_id: int | None) -> DatasetSheet:
    if sheet_id is None:
        sheet = dataset.active_sheet
        if sheet is None:
            raise NotFoundError("This dataset has no readable sheets.")
        return sheet
    for sheet in dataset.sheets:
        if sheet.id == sheet_id:
            return sheet
    raise NotFoundError("Sheet not found in this dataset.")


def count_for_user(db: Session, user_id: int) -> int:
    return db.scalar(select(func.count(Dataset.id)).where(Dataset.user_id == user_id)) or 0
