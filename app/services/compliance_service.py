from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_event import AuditEvent


ACCOUNT_RESOURCE_TYPES = {
    "account",
    "client_account",
    "customer_account",
}

ACCESS_EVENT_KEYWORDS = {
    "ACCESS",
    "ACCESSED",
    "VIEW",
    "VIEWED",
    "READ",
    "READING",
}


class ComplianceService:

    @staticmethod
    def normalize_value(value: str) -> str:
        return value.strip().upper().replace("-", "_").replace(" ", "_")

    @staticmethod
    def is_account_access_event(event: AuditEvent) -> bool:
        resource_type = ComplianceService.normalize_value(
            event.resource_type
        ).lower()

        event_type = ComplianceService.normalize_value(
            event.event_type
        )

        if resource_type not in ACCOUNT_RESOURCE_TYPES:
            return False

        return any(
            keyword in event_type
            for keyword in ACCESS_EVENT_KEYWORDS
        )

    @staticmethod
    def determine_outcome(event: AuditEvent) -> str:
        event_type = ComplianceService.normalize_value(
            event.event_type
        )

        payload = event.payload or {}

        if not isinstance(payload, dict):
            payload = {}

        payload_status = (
            payload.get("status")
            or payload.get("outcome")
            or payload.get("result")
            or ""
        )

        status_value = ComplianceService.normalize_value(
            str(payload_status)
        )

        denied_values = {
            "DENIED",
            "FAILED",
            "FAILURE",
            "REJECTED",
            "UNAUTHORIZED",
            "FORBIDDEN",
        }

        success_values = {
            "SUCCESS",
            "SUCCEEDED",
            "ALLOWED",
            "APPROVED",
            "COMPLETED",
        }

        if (
            "DENIED" in event_type
            or "FAILED" in event_type
            or status_value in denied_values
        ):
            return "DENIED"

        if status_value in success_values:
            return "SUCCESS"

        return "UNKNOWN"

    @staticmethod
    def generate_access_report(
        db: Session,
        from_timestamp: datetime | None = None,
        to_timestamp: datetime | None = None,
        actor_id: str | None = None,
        resource_id: str | None = None,
        event_type: str | None = None,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> dict:

        if (
            from_timestamp is not None
            and to_timestamp is not None
            and from_timestamp > to_timestamp
        ):
            raise ValueError(
                "'from' timestamp cannot be later than 'to' timestamp."
            )

        query = select(AuditEvent).order_by(
            AuditEvent.sequence_number.desc()
        )

        if from_timestamp is not None:
            query = query.where(
                AuditEvent.event_timestamp >= from_timestamp
            )

        if to_timestamp is not None:
            query = query.where(
                AuditEvent.event_timestamp <= to_timestamp
            )

        if actor_id:
            query = query.where(
                AuditEvent.actor_id == actor_id
            )

        if resource_id:
            query = query.where(
                AuditEvent.resource_id == resource_id
            )

        if event_type:
            query = query.where(
                AuditEvent.event_type == event_type
            )

        # Fetch matching database records.
        candidate_events = db.scalars(query).all()

        # Normalize the records to client-account access events.
        account_access_events = [
            event
            for event in candidate_events
            if ComplianceService.is_account_access_event(event)
        ]

        # Determine the outcome for each event.
        classified_events = []

        for event in account_access_events:
            outcome = ComplianceService.determine_outcome(event)

            if status and outcome != status:
                continue

            classified_events.append((event, outcome))

        total_attempts = len(classified_events)

        successful_attempts = sum(
            outcome == "SUCCESS"
            for _, outcome in classified_events
        )

        denied_attempts = sum(
            outcome == "DENIED"
            for _, outcome in classified_events
        )

        unknown_outcomes = sum(
            outcome == "UNKNOWN"
            for _, outcome in classified_events
        )

        # Apply pagination after classification and filtering.
        paginated_events = classified_events[
            offset:offset + limit
        ]

        records = []

        for event, outcome in paginated_events:
            records.append({
                "sequence_number": event.sequence_number,
                "event_type": event.event_type,
                "actor_id": event.actor_id,
                "resource_type": event.resource_type,
                "resource_id": event.resource_id,
                "event_timestamp": event.event_timestamp,
                "outcome": outcome,
            })

        return {
            "report_type": "CLIENT_ACCOUNT_ACCESS",
            "generated_at": datetime.now(timezone.utc),
            "from_timestamp": from_timestamp,
            "to_timestamp": to_timestamp,
            "filters": {
                "actor_id": actor_id,
                "resource_id": resource_id,
                "event_type": event_type,
                "status": status,
            },
            "summary": {
                "total_attempts": total_attempts,
                "successful_attempts": successful_attempts,
                "denied_attempts": denied_attempts,
                "unknown_outcomes": unknown_outcomes,
            },
            "records": records,
            "limit": limit,
            "offset": offset,
        }