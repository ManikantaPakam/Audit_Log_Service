import uuid

from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AuditRedactionRecord(Base):

    __tablename__ = "audit_redaction_records"

    __table_args__ = (
        Index(
            "ix_audit_redaction_records_sequence_number",
            "sequence_number",
        ),
        Index(
            "ix_audit_redaction_records_created_at",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    sequence_number: Mapped[int] = mapped_column(
        ForeignKey(
            "audit_events.sequence_number",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    redacted_fields: Mapped[list] = mapped_column(
        JSONB,
        nullable=False,
    )

    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    redacted_by: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )