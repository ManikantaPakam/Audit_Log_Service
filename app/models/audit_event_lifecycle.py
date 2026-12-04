from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime
from app.core.database import Base


class AuditEventLifecycle(Base):
    __tablename__ = "audit_event_lifecycle"

    sequence_number: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "audit_events.sequence_number",
            ondelete="RESTRICT",
        ),
        primary_key=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ARCHIVED",
    )

    archived_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    retention_days_applied: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('ARCHIVED')",
            name="ck_audit_event_lifecycle_status",
        ),
    )