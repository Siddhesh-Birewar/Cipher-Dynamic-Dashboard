"""Strict Pydantic v2 schemas for B08 Citizen Communication, Timeline & Audit."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ChannelLiteral = Literal["INTERNAL_PORTAL", "EMAIL", "SMS"]
DeliveryStatusLiteral = Literal[
    "DRAFT",
    "QUEUED",
    "SENT",
    "DELIVERED",
    "FAILED",
    "UNAVAILABLE",
    "CANCELLED",
]
MessageDirectionLiteral = Literal["OUTBOUND_OFFICER", "INBOUND_CITIZEN", "INTERNAL_DRAFT"]
MessageKindLiteral = Literal[
    "CITIZEN_MESSAGE",
    "OFFICER_REPLY",
    "STATUS_UPDATE",
    "INFO_REQUEST",
    "EVIDENCE_REQUEST",
    "RESOLUTION_NOTICE",
    "ESCALATION_NOTICE",
    "CITIZEN_CONFIRMATION",
    "CITIZEN_DISPUTE",
    "INTERNAL_DRAFT",
]
VerificationStatusLiteral = Literal[
    "VERIFIED",
    "UNVERIFIED",
    "NOT_PROVIDED",
    "RESTRICTED",
    "UNAVAILABLE",
]
ResponseReviewStatusLiteral = Literal[
    "NOT_APPLICABLE",
    "PENDING_REVIEW",
    "ACCEPTED",
    "NEEDS_CLARIFICATION",
]
TranslationProvenanceLiteral = Literal[
    "NONE",
    "AUTHORED_MULTILINGUAL_TEMPLATE",
    "OFFICER_TRANSLATED",
    "UNAVAILABLE_NO_PROVIDER",
]
TimelineVisibilityScopeLiteral = Literal["OFFICER_INTERNAL", "CITIZEN_SAFE"]


class CitizenContactProfileModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    citizen_identifier: str
    display_name_masked: str
    display_name_authorized: str | None = None
    is_identity_masked: bool = True
    phone_masked: str | None = None
    phone_authorized: str | None = None
    phone_verification_status: VerificationStatusLiteral = "NOT_PROVIDED"
    email_masked: str | None = None
    email_authorized: str | None = None
    email_verification_status: VerificationStatusLiteral = "NOT_PROVIDED"
    preferred_language: str = "en"
    preferred_channel: ChannelLiteral = "INTERNAL_PORTAL"
    allow_portal_messages: bool = True
    allow_email_messages: bool = False
    allow_sms_messages: bool = False
    communication_restriction_note: str | None = None
    contact_provenance: str = "INTAKE_RECORD"
    record_version: int = 1
    updated_at: datetime


class CommunicationProviderStatusModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: ChannelLiteral
    available: bool
    mode: Literal["INTERNAL_PORTAL", "LOCAL_TEST_SIMULATOR", "UNCONFIGURED"]
    is_simulated: bool = False
    provider_label: str
    reason: str


class CommunicationTemplateVariantModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: str
    subject: str
    body: str


class CommunicationTemplateModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: str
    template_version: str
    message_kind: MessageKindLiteral
    label: str
    provenance: Literal["DEMONSTRATION", "VERIFIED_OFFICIAL"] = "DEMONSTRATION"
    is_verified_official_notice: bool = False
    allowed_variables: list[str] = Field(default_factory=list)
    variants: dict[str, CommunicationTemplateVariantModel] = Field(default_factory=dict)


class CommunicationDeliveryAttemptModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    attempt_id: str
    message_id: str
    grievance_id: str
    attempt_number: int
    channel: ChannelLiteral
    provider_name: str
    is_simulated: bool = False
    status: DeliveryStatusLiteral
    provider_message_ref: str | None = None
    failure_reason: str | None = None
    acknowledged_at: datetime | None = None
    created_at: datetime


class CommunicationMessageModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: str
    grievance_id: str
    thread_id: str
    reply_to_message_id: str | None = None
    linked_info_request_id: str | None = None
    direction: MessageDirectionLiteral
    message_kind: MessageKindLiteral
    is_citizen_visible: bool = False
    channel: ChannelLiteral
    language: str = "en"
    sender_type: Literal["OFFICER", "CITIZEN", "SYSTEM"]
    sender_id: str
    sender_display_name: str
    recipient_ref: str
    template_id: str | None = None
    template_version: str | None = None
    subject: str
    original_body: str
    translated_body: str | None = None
    translation_language: str | None = None
    translation_provenance: TranslationProvenanceLiteral = "NONE"
    translation_reviewed_by_actor_id: str | None = None
    attachment_evidence_ids: list[str] = Field(default_factory=list)
    delivery_status: DeliveryStatusLiteral
    delivery_mode_label: Literal["INTERNAL_PORTAL", "LOCAL_TEST_SIMULATED", "UNCONFIGURED"]
    is_simulated: bool = False
    delivery_processing_model: str = (
        "SYNCHRONOUS_REQUEST_OR_SIGNED_WEBHOOK (no background worker)"
    )
    provider_name: str
    provider_message_ref: str | None = None
    retry_count: int = 0
    max_retries: int = 3
    failure_reason: str | None = None
    correlation_id: str
    idempotency_key: str
    response_deadline_at: datetime | None = None
    required_evidence_items: list[str] = Field(default_factory=list)
    review_status: ResponseReviewStatusLiteral = "NOT_APPLICABLE"
    reviewed_by_actor_id: str | None = None
    review_note: str | None = None
    reviewed_at: datetime | None = None
    record_version: int = 1
    created_at: datetime
    updated_at: datetime
    delivery_attempts: list[CommunicationDeliveryAttemptModel] = Field(default_factory=list)


class CaseCommunicationWorkspaceResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    contact_profile: CitizenContactProfileModel
    provider_statuses: list[CommunicationProviderStatusModel] = Field(default_factory=list)
    templates: list[CommunicationTemplateModel] = Field(default_factory=list)
    template_provenance_notice: str
    citizen_portal_integration_available: bool = False
    citizen_portal_dependency_notice: str
    can_mutate_communications: bool = False
    can_update_contact_preferences: bool = False
    messages: list[CommunicationMessageModel] = Field(default_factory=list)


class UpdateContactPreferencesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preferred_language: Literal["en", "hi", "mr"] | None = None
    preferred_channel: ChannelLiteral | None = None
    allow_portal_messages: bool | None = None
    allow_email_messages: bool | None = None
    allow_sms_messages: bool | None = None
    reason: str = Field(min_length=5, max_length=500)
    expected_record_version: int = Field(ge=1)


class CreateCommunicationMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_kind: Literal[
        "OFFICER_REPLY",
        "STATUS_UPDATE",
        "INFO_REQUEST",
        "EVIDENCE_REQUEST",
        "RESOLUTION_NOTICE",
        "ESCALATION_NOTICE",
        "INTERNAL_DRAFT",
    ] = "OFFICER_REPLY"
    channel: ChannelLiteral = "INTERNAL_PORTAL"
    language: Literal["en", "hi", "mr"] = "en"
    save_as_draft: bool = False
    send_immediately: bool = True
    thread_id: str | None = Field(default=None, max_length=64)
    reply_to_message_id: str | None = Field(default=None, max_length=64)
    template_id: str | None = Field(default=None, max_length=80)
    template_variables: dict[str, str] = Field(default_factory=dict)
    subject: str | None = Field(default=None, max_length=250)
    body: str | None = Field(default=None, max_length=4000)
    translated_body: str | None = Field(default=None, max_length=4000)
    translation_language: Literal["en", "hi", "mr"] | None = None
    translation_reviewed: bool = False
    attachment_evidence_ids: list[str] = Field(default_factory=list)
    required_evidence_items: list[str] = Field(default_factory=list)
    response_deadline_at: datetime | None = None
    transition_to_clarification: bool = False
    expected_grievance_version: int | None = Field(default=None, ge=1)
    idempotency_key: str = Field(min_length=8, max_length=120)


class RetryDeliveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=5, max_length=500)
    expected_record_version: int = Field(ge=1)


class ProviderDeliveryAckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_name: str = Field(min_length=2, max_length=80)
    provider_message_ref: str = Field(min_length=2, max_length=120)
    delivery_status: Literal["SENT", "DELIVERED", "FAILED"]
    failure_reason: str | None = Field(default=None, max_length=500)


class ReviewCitizenResponseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["ACCEPTED", "NEEDS_CLARIFICATION"]
    review_note: str = Field(min_length=5, max_length=1000)
    resume_investigation: bool = False
    expected_message_version: int = Field(ge=1)
    expected_grievance_version: int | None = Field(default=None, ge=1)


class CitizenPortalResponseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    citizen_identifier: str = Field(min_length=3, max_length=120)
    response_kind: Literal[
        "CITIZEN_MESSAGE",
        "CITIZEN_CONFIRMATION",
        "CITIZEN_DISPUTE",
    ] = "CITIZEN_MESSAGE"
    reply_to_message_id: str | None = Field(default=None, max_length=64)
    language: str = Field(default="en", min_length=2, max_length=16)
    subject: str = Field(min_length=3, max_length=250)
    body: str = Field(min_length=3, max_length=4000)
    attachment_evidence_ids: list[str] = Field(default_factory=list)
    idempotency_key: str = Field(min_length=8, max_length=120)


class ConsolidatedTimelineEventModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    grievance_id: str
    category: Literal[
        "REGISTRATION",
        "CLASSIFICATION",
        "PRIORITY",
        "ASSIGNMENT",
        "EVIDENCE",
        "DUPLICATE",
        "SLA",
        "ESCALATION",
        "WORKFLOW",
        "TASK",
        "INFO_REQUEST",
        "COMMUNICATION",
        "RESOLUTION",
        "LIFECYCLE",
    ]
    event_type: str
    title: str
    description: str
    actor_id: str
    actor_name: str
    actor_role: str
    source_provenance: str
    is_internal_only: bool = False
    occurred_at: datetime
    metadata: dict[str, str] = Field(default_factory=dict)


class ConsolidatedTimelineResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    visibility_scope: TimelineVisibilityScopeLiteral
    total: int
    page: int
    page_size: int
    has_next: bool
    items: list[ConsolidatedTimelineEventModel] = Field(default_factory=list)


class CaseAuditEntryModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    audit_entry_id: str
    grievance_id: str
    sequence_number: int | None = None
    event_type: str
    outcome: Literal["SUCCESS", "DENIED"]
    actor_id: str | None = None
    actor_role: str | None = None
    target_resource: str
    previous_value: dict[str, Any] = Field(default_factory=dict)
    updated_value: dict[str, Any] = Field(default_factory=dict)
    reason: str
    correlation_id: str
    relevant_record_version: int | None = None
    source_provenance: str
    prev_entry_hash: str | None = None
    entry_hash: str | None = None
    created_at: datetime


class CaseAuditHistoryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    total: int
    page: int
    page_size: int
    has_next: bool
    chain_verified: bool
    chain_note: str
    items: list[CaseAuditEntryModel] = Field(default_factory=list)
