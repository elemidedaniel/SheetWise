from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import SavedChart, User
from app.repositories import analyses as repo
from app.repositories import datasets as datasets_repo
from app.schemas.chart import (
    ChartPreviewRequest,
    ChartPreviewResponse,
    RecommendRequest,
    SaveChartRequest,
    SavedChartOut,
)
from app.services.charts import build_chart, recommend_chart_types

router = APIRouter(prefix="/charts", tags=["charts"])


@router.post("/preview", response_model=ChartPreviewResponse)
def preview(body: ChartPreviewRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dataset = datasets_repo.get_owned(db, user.id, body.dataset_id)
    sheet = datasets_repo.get_sheet(dataset, body.sheet_id)
    chart, notes = build_chart(body.config, dataset, sheet)
    recs = recommend_chart_types(sheet.schema_metadata, body.config.x_column, body.config.y_column)
    return ChartPreviewResponse(config=body.config.model_dump(), data=chart, recommended_types=recs, notes=notes)


@router.post("/recommend")
def recommend(body: RecommendRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dataset = datasets_repo.get_owned(db, user.id, body.dataset_id)
    sheet = datasets_repo.get_sheet(dataset, body.sheet_id)
    return {"recommended_types": recommend_chart_types(sheet.schema_metadata, body.x_column, body.y_column)}


@router.get("", response_model=list[SavedChartOut])
def list_charts(dataset_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return repo.list_charts(db, user.id, dataset_id)


@router.post("", response_model=SavedChartOut, status_code=status.HTTP_201_CREATED)
def save_chart(body: SaveChartRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dataset = datasets_repo.get_owned(db, user.id, body.dataset_id)
    sheet = datasets_repo.get_sheet(dataset, body.sheet_id)
    chart, notes = build_chart(body.config, dataset, sheet)  # recompute server side; never trust client data
    config = body.config.model_dump()
    config["sheet_id"] = sheet.id
    config["sheet_name"] = sheet.sheet_name
    item = SavedChart(user_id=user.id, dataset_id=dataset.id, dataset_name=dataset.name, title=body.title.strip(),
                      chart_configuration=config, chart_data={**chart, "notes": notes})
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("/{chart_id}", response_model=SavedChartOut)
def get_chart(chart_id: int, refresh: bool = False, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = repo.get_chart(db, user.id, chart_id)
    if refresh and item.dataset_id:
        from app.schemas.chart import ChartConfig

        dataset = datasets_repo.get_owned(db, user.id, item.dataset_id)
        cfg = dict(item.chart_configuration)
        sheet_id = cfg.pop("sheet_id", None)
        cfg.pop("sheet_name", None)
        sheet = datasets_repo.get_sheet(dataset, sheet_id if any(s.id == sheet_id for s in dataset.sheets) else None)
        chart, notes = build_chart(ChartConfig.model_validate(cfg), dataset, sheet)
        item.chart_data = {**chart, "notes": notes}
        db.commit()
        db.refresh(item)
    return item


@router.delete("/{chart_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chart(chart_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = repo.get_chart(db, user.id, chart_id)
    db.delete(item)
    db.commit()
    return None
