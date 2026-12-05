from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.audit_event import AuditEvent
from app.models.audit_event_lifecycle import AuditEventLifecycle


def archive_expired_events(
    db: Session,
    as_of: datetime | None = None,
) -> dict:
    """
    Archive audit events older than the configured retention period.

    Original audit event records are never modified or deleted.

    Args:
        db: SQLAlchemy database session.
        as_of: Reference time. Used for deterministic testing.
               The API does not allow clients to provide this value.

    Returns:
        Archive operation summary.
    """

    retention_days = settings.RETENTION_DAYS

    if retention_days <= 0:
        raise ValueError("RETENTION_DAYS must be greater than zero.")

    if as_of is None:
        as_of = datetime.now(timezone.utc)

    elif not isinstance(as_of, datetime):
        raise TypeError("as_of must be a datetime object.")

    elif as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError(
            "as_of must contain valid timezone information."
        )

    else:
        as_of = as_of.astimezone(timezone.utc)

    cutoff_timestamp = as_of - timedelta(days=retention_days)

    try:
        # Find expired events that have not already been archived.
        statement = (
            select(AuditEvent.sequence_number)
            .outerjoin(
                AuditEventLifecycle,
                AuditEvent.sequence_number
                == AuditEventLifecycle.sequence_number,
            )
            .where(
                AuditEvent.event_timestamp < cutoff_timestamp,
                AuditEventLifecycle.sequence_number.is_(None),
            )
            .order_by(AuditEvent.sequence_number)
        )

        expired_sequences = list(db.scalars(statement).all())

        if not expired_sequences:
            return {
                "retention_days": retention_days,
                "cutoff_timestamp": cutoff_timestamp,
                "archived_count": 0,
                "archived_sequence_numbers": [],
            }

        lifecycle_records = [
            AuditEventLifecycle(
                sequence_number=sequence_number,
                status="ARCHIVED",
                archived_at=as_of,
                retention_days_applied=retention_days,
            )
            for sequence_number in expired_sequences
        ]

        db.add_all(lifecycle_records)
        db.commit()

        return {
            "retention_days": retention_days,
            "cutoff_timestamp": cutoff_timestamp,
            "archived_count": len(expired_sequences),
            "archived_sequence_numbers": expired_sequences,
        }

    except Exception:
        db.rollback()
        raise