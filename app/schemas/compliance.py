from datetime import datetime

from pydantic import Field

from app.schemas.audit import AuditSchema


class ComplianceAccessRecord(AuditSchema):
    sequence_number: int
    event_type: str
    actor_id: str
    resource_type: str
    resource_id: str
    event_timestamp: datetime
    outcome: str


class ComplianceAccessSummary(AuditSchema):
    total_attempts: int
    successful_attempts: int
    denied_attempts: int
    unknown_outcomes: int


class ComplianceAccessReportResponse(AuditSchema):
    report_type: str = "CLIENT_ACCOUNT_ACCESS"
    generated_at: datetime
    from_timestamp: datetime | None = None
    to_timestamp: datetime | None = None

    filters: dict[str, str | None]
    summary: ComplianceAccessSummary

    records: list[ComplianceAccessRecord]

    limit: int
    offset: int