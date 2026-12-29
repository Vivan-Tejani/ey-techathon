"""Pydantic models for the shared Pramaan-AI data and API contract."""

from typing import Any, Literal
from pydantic import BaseModel, Field, model_validator

ExtractionStatus = Literal["readable", "unreadable", "needs_confirmation"]
WorkflowStatus = Literal[
    "pending", "retry", "consistent", "conflict", "needs_review", "escalated"
]
HandoffStatus = Literal[
    "in_progress",
    "ready_for_review",
    "submitted_for_review",
    "submitted_with_open_issues",
]
Modality = Literal["audio", "photo", "pdf", "note"]
ActionType = Literal["confirm", "correct", "escalate", "submit_for_review"]


class RuleResult(BaseModel):
    rule_id: str
    passed: bool
    summary: str


class ArtifactRecord(BaseModel):
    id: str
    session_id: str
    item_id: str
    modality: Modality
    filename: str
    content_type: str
    quality_status: ExtractionStatus
    quality_reason: str | None = None
    url: str
    captured_at: str
    client_request_id: str | None = None


class ObservationCandidate(BaseModel):
    id: str
    session_id: str
    item_id: str
    source_id: str
    modality: Modality
    value: Any = None
    unit: str | None = None
    raw_excerpt: str | None = None
    extraction_status: ExtractionStatus
    failure_reason: str | None = None
    source_locator: dict[str, Any] | None = None
    is_worker_correction: bool = False
    is_confirmed: bool = False
    confirmed_by: str | None = None
    created_at: str


class ItemResult(BaseModel):
    item_id: str
    title: str
    status: WorkflowStatus
    reason: str
    candidate_ids: list[str] = Field(default_factory=list)
    next_action: str
    rule_result: RuleResult | None = None
    escalation_reason: str | None = None


class CalculationSummary(BaseModel):
    rule_id: str
    open_items_count: int
    total_mandatory_items: int


class AuditEvent(BaseModel):
    event_id: str
    session_id: str
    event_type: str
    item_id: str | None = None
    actor: str
    detail: str
    metadata: dict[str, Any] | None = None
    timestamp: str


class CreateSessionRequest(BaseModel):
    pack_id: str = "demo-equipment-check"
    pack_version: str = "1.0.0"


class ActionRequest(BaseModel):
    action: ActionType
    item_id: str | None = None
    candidate_id: str | None = None
    value: Any = None
    unit: str | None = None
    reason: str | None = None
    actor: str = "worker"

    @model_validator(mode="after")
    def _validate_action_fields(self) -> "ActionRequest":
        if self.action != "submit_for_review" and not self.item_id:
            raise ValueError(f"item_id is required for action '{self.action}'.")
        if self.action == "confirm" and not self.candidate_id:
            raise ValueError("candidate_id is required for action 'confirm'.")
        if self.action == "correct" and self.value is None:
            raise ValueError("value is required for action 'correct'.")
        return self


class SessionResponse(BaseModel):
    session_id: str
    pack_id: str
    pack_version: str
    is_illustrative: bool = True
    handoff_status: HandoffStatus
    created_at: str
    updated_at: str
    items: list[ItemResult]
    artifacts: list[ArtifactRecord] = Field(default_factory=list)
    observations: list[ObservationCandidate] = Field(default_factory=list)
    calculation_summary: CalculationSummary


class DossierSummary(BaseModel):
    total_items: int
    consistent: int
    conflict: int
    missing_or_pending: int
    retry: int
    needs_review: int
    escalated: int


class DossierResponse(BaseModel):
    session_id: str
    pack_id: str
    pack_version: str
    is_illustrative: bool = True
    handoff_status: HandoffStatus
    created_at: str
    updated_at: str
    summary: DossierSummary
    calculation_summary: CalculationSummary
    item_results: list[ItemResult]
    artifacts: list[ArtifactRecord]
    observations: list[ObservationCandidate]
    audit_history: list[AuditEvent]
