import uuid
from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel, EmailStr, field_validator


# ─── Template Schemas ────────────────────────────────────────────────────────

class TemplateCreate(BaseModel):
    name: str
    subject: str
    body_html: str
    body_text: Optional[str] = None
    variables: list[str] = []
    organization_id: Optional[str] = None

    @field_validator("name")
    @classmethod
    def name_must_be_slug_friendly(cls, v: str) -> str:
        if not v.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Template name must be alphanumeric with underscores/hyphens only")
        return v.lower()


class TemplateUpdate(BaseModel):
    subject: Optional[str] = None
    body_html: Optional[str] = None
    body_text: Optional[str] = None
    variables: Optional[list[str]] = None
    is_active: Optional[bool] = None


class TemplateResponse(BaseModel):
    id: uuid.UUID
    name: str
    subject: str
    body_html: str
    body_text: Optional[str]
    variables: list[str]
    version: int
    is_active: bool
    organization_id: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ─── Notification Schemas ─────────────────────────────────────────────────────

class NotificationSendRequest(BaseModel):
    template_name: Optional[str] = None        # use a saved template
    recipient_email: EmailStr
    recipient_name: Optional[str] = None
    subject: Optional[str] = None              # required if no template
    body_html: Optional[str] = None            # required if no template
    body_text: Optional[str] = None
    variables: dict[str, Any] = {}             # injected into template
    priority: str = "normal"
    scheduled_at: Optional[datetime] = None
    organization_id: Optional[str] = None
    metadata: dict[str, Any] = {}

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v: str) -> str:
        allowed = {"low", "normal", "high", "critical"}
        if v not in allowed:
            raise ValueError(f"Priority must be one of {allowed}")
        return v


class BulkRecipient(BaseModel):
    email: EmailStr
    name: Optional[str] = None
    variables: dict[str, Any] = {}            # per-recipient variable overrides


class BulkNotificationRequest(BaseModel):
    template_name: str
    recipients: list[BulkRecipient]
    priority: str = "normal"
    scheduled_at: Optional[datetime] = None
    organization_id: Optional[str] = None
    global_variables: dict[str, Any] = {}    # applied to all recipients


class NotificationStatusResponse(BaseModel):
    id: uuid.UUID
    status: str
    recipient_email: str
    subject: str
    priority: str
    retry_count: int
    max_retries: int
    last_error: Optional[str]
    provider_message_id: Optional[str]
    created_at: datetime
    sent_at: Optional[datetime]
    delivered_at: Optional[datetime]
    failed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class BulkNotificationResponse(BaseModel):
    total: int
    queued: int
    failed: int
    notification_ids: list[uuid.UUID]


# ─── Analytics Schemas ────────────────────────────────────────────────────────

class DeliverySummary(BaseModel):
    total_sent: int
    delivered: int
    failed: int
    queued: int
    delivery_rate: float
    failure_rate: float


class TemplateStats(BaseModel):
    template_id: uuid.UUID
    template_name: str
    total_sent: int
    delivered: int
    failed: int
    avg_retries: float
    delivery_rate: float


class FailureBreakdown(BaseModel):
    reason: str
    count: int
    percentage: float
