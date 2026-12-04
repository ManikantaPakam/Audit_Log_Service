import copy
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_event import AuditEvent
from app.models.audit_redaction_record import AuditRedactionRecord
from app.schemas.redaction import RedactionCreate


REDACTED_VALUE = "[REDACTED]"


class RedactionService:

    @staticmethod
    def parse_json_pointer(path: str) -> list[str]:

        if not path.startswith("/") or path == "/":
            raise ValueError(f"Invalid JSON Pointer: {path}")

        segments = path[1:].split("/")
        result = []

        for segment in segments:

            if re.search(r"~(?![01])", segment):
                raise ValueError(f"Invalid JSON Pointer: {path}")

            segment = segment.replace("~1", "/")
            segment = segment.replace("~0", "~")

            result.append(segment)

        return result

    @staticmethod
    def get_array_index(segment: str, length: int) -> int:

        if not segment.isdigit():
            raise ValueError(f"Invalid array index: {segment}")

        if len(segment) > 1 and segment.startswith("0"):
            raise ValueError(f"Invalid array index: {segment}")

        index = int(segment)

        if index >= length:
            raise ValueError(f"Array index does not exist: {segment}")

        return index

    @classmethod
    def validate_pointer(cls, payload: dict, path: str) -> None:

        segments = cls.parse_json_pointer(path)
        current = payload

        for segment in segments:

            if isinstance(current, dict):

                if segment not in current:
                    raise ValueError(f"Field does not exist: {path}")

                current = current[segment]

            elif isinstance(current, list):

                index = cls.get_array_index(segment, len(current))
                current = current[index]

            else:
                raise ValueError(f"Cannot traverse JSON path: {path}")

    @classmethod
    def redact_pointer(cls, payload: dict, path: str) -> None:

        segments = cls.parse_json_pointer(path)
        current = payload

        for segment in segments[:-1]:

            # An earlier operation may already have redacted
            # a parent field. In that case, nothing more is needed.
            if current == REDACTED_VALUE:
                return

            if isinstance(current, dict):

                if segment not in current:
                    raise ValueError(f"Field does not exist: {path}")

                current = current[segment]

            elif isinstance(current, list):

                index = cls.get_array_index(segment, len(current))
                current = current[index]

            else:
                return

        if current == REDACTED_VALUE:
            return

        final_segment = segments[-1]

        if isinstance(current, dict):

            if final_segment not in current:
                raise ValueError(f"Field does not exist: {path}")

            current[final_segment] = REDACTED_VALUE

        elif isinstance(current, list):

            index = cls.get_array_index(final_segment, len(current))
            current[index] = REDACTED_VALUE

        else:
            raise ValueError(f"Invalid JSON Pointer: {path}")

    @classmethod
    def create_redaction(
        cls,
        db: Session,
        sequence_number: int,
        request: RedactionCreate,
    ) -> AuditRedactionRecord:

        try:

            statement = select(AuditEvent).where(
                AuditEvent.sequence_number == sequence_number
            )

            event = db.execute(statement).scalar_one_or_none()

            if event is None:
                raise LookupError(
                    f"Audit event {sequence_number} not found."
                )

            for path in request.redacted_fields:
                cls.validate_pointer(event.payload, path)

            record = AuditRedactionRecord(
                sequence_number=sequence_number,
                redacted_fields=request.redacted_fields,
                reason=request.reason,
                redacted_by=request.redacted_by,
            )

            db.add(record)
            db.commit()
            db.refresh(record)

            return record

        except Exception:
            db.rollback()
            raise

    @classmethod
    def apply_redactions(
        cls,
        db: Session,
        events: list[AuditEvent],
    ) -> list[dict]:

        if not events:
            return []

        sequence_numbers = [
            event.sequence_number
            for event in events
        ]

        statement = (
            select(AuditRedactionRecord)
            .where(
                AuditRedactionRecord.sequence_number.in_(sequence_numbers)
            )
            .order_by(
                AuditRedactionRecord.created_at,
                AuditRedactionRecord.id,
            )
        )

        records = db.execute(statement).scalars().all()

        redactions_by_sequence = {}

        for record in records:

            redactions_by_sequence.setdefault(
                record.sequence_number,
                [],
            ).extend(record.redacted_fields)

        response_events = []

        for event in events:

            # Never modify the SQLAlchemy model's original payload.
            payload = copy.deepcopy(event.payload)

            paths = redactions_by_sequence.get(
                event.sequence_number,
                [],
            )

            for path in paths:
                cls.redact_pointer(payload, path)

            response_events.append({
                "id": event.id,
                "sequence_number": event.sequence_number,
                "event_type": event.event_type,
                "actor_id": event.actor_id,
                "resource_type": event.resource_type,
                "resource_id": event.resource_id,
                "payload": payload,
                "event_timestamp": event.event_timestamp,
                "content_hash": event.content_hash,
                "previous_hash": event.previous_hash,
                "record_hash": event.record_hash,
            })

        return response_events