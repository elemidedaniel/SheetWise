from app.schemas.common import UTCDateTime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.operations import AnalysisOperation


class AskRequest(BaseModel):
    dataset_id: int
    question: str = Field(min_length=2, max_length=1000)
    sheet_id: int | None = None
    conversation_id: int | None = None

    @field_validator("question")
    @classmethod
    def _strip(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Type a question about your data.")
        return value


class RunOperationRequest(BaseModel):
    dataset_id: int
    sheet_id: int | None = None
    operation: AnalysisOperation
    save: bool = False
    question: str | None = Field(default=None, max_length=1000)


class AnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dataset_id: int | None
    dataset_name: str
    sheet_name: str | None
    conversation_id: int | None
    question: str
    structured_operation: dict[str, Any] | None
    computed_result: dict[str, Any] | None
    ai_explanation: dict[str, Any] | None
    explanation_source: str | None
    execution_status: Literal["completed", "clarification", "unanswerable", "failed"] | str
    error_message: str | None
    model: str | None
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float
    latency_ms: int
    created_at: UTCDateTime


class AnalysisSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dataset_id: int | None
    dataset_name: str
    conversation_id: int | None
    question: str
    execution_status: str
    explanation_source: str | None
    answer: str | None = None
    created_at: UTCDateTime


class AnalysisList(BaseModel):
    items: list[AnalysisSummary]
    total: int


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dataset_id: int | None
    title: str
    created_at: UTCDateTime
    updated_at: UTCDateTime | None


class ConversationDetail(ConversationOut):
    analyses: list[AnalysisOut]


class OperationResult(BaseModel):
    operation: dict[str, Any]
    result: dict[str, Any]
    analysis_id: int | None = None
