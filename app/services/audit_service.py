import uuid

from datetime import datetime, timezone

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.constants import (
    CHAIN_STATE_ID,
    GENESIS_HASH,
)

from app.models.audit_event import AuditEvent
from app.models.chain_state import ChainState

from app.schemas.audit import AuditEventCreate

from app.services.hash_service import (
    generate_content_hash,
    generate_record_hash,
)


class AuditService:

    @staticmethod
    def create_event(
        db: Session,
        event_data: AuditEventCreate,
    ) -> AuditEvent:

        try:
            # Lock the chain state row to serialize writes.
            chain_state = db.scalar(
                select(ChainState)
                .where(ChainState.id == CHAIN_STATE_ID)
                .with_for_update()
            )

            if chain_state is None:
                raise RuntimeError(
                    "Chain state is not initialized. "
                    "Run the database initialization SQL first."
                )

            # Generate sequence number.
            sequence_number = (
                chain_state.last_sequence_number + 1
            )

            # Server-generated timestamp.
            event_timestamp = datetime.now(timezone.utc)

            # Generate event ID before hashing.
            event_id = uuid.uuid4()

            # Previous event hash.
            previous_hash = chain_state.last_record_hash

            # Generate content hash.
            content_hash = generate_content_hash(
                event_id=event_id,
                event_type=event_data.event_type,
                actor_id=event_data.actor_id,
                resource_type=event_data.resource_type,
                resource_id=event_data.resource_id,
                payload=event_data.payload,
                event_timestamp=event_timestamp,
            )

            # Generate current record hash.
            record_hash = generate_record_hash(
                sequence_number=sequence_number,
                previous_hash=previous_hash,
                content_hash=content_hash,
            )

            # Create audit event.
            audit_event = AuditEvent(
                id=event_id,
                sequence_number=sequence_number,
                event_type=event_data.event_type,
                actor_id=event_data.actor_id,
                resource_type=event_data.resource_type,
                resource_id=event_data.resource_id,
                payload=event_data.payload,
                event_timestamp=event_timestamp,
                content_hash=content_hash,
                previous_hash=previous_hash,
                record_hash=record_hash,
            )

            db.add(audit_event)

            # Update chain state.
            chain_state.last_sequence_number = sequence_number
            chain_state.last_record_hash = record_hash

            # Both changes commit together.
            db.commit()

            db.refresh(audit_event)

            return audit_event

        except Exception:
            db.rollback()
            raise

    @staticmethod
    def get_events(
        db: Session,
        actor_id: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        event_type: str | None = None,
        from_timestamp: datetime | None = None,
        to_timestamp: datetime | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[AuditEvent], int]:

        query = select(AuditEvent)

        if actor_id:
            query = query.where(
                AuditEvent.actor_id == actor_id
            )

        if resource_type:
            query = query.where(
                AuditEvent.resource_type == resource_type
            )

        if resource_id:
            query = query.where(
                AuditEvent.resource_id == resource_id
            )

        if event_type:
            query = query.where(
                AuditEvent.event_type == event_type
            )

        if from_timestamp:
            query = query.where(
                AuditEvent.event_timestamp >= from_timestamp
            )

        if to_timestamp:
            query = query.where(
                AuditEvent.event_timestamp <= to_timestamp
            )

        count_query = select(func.count()).select_from(
            query.subquery()
        )

        total = db.scalar(count_query) or 0

        events = db.scalars(
            query
            .order_by(AuditEvent.sequence_number.asc())
            .offset(offset)
            .limit(limit)
        ).all()

        return list(events), total

    @staticmethod
    def verify_chain(db: Session) -> dict:

        events = db.scalars(
            select(AuditEvent).order_by(
                AuditEvent.sequence_number.asc()
            )
        ).all()

        chain_state = db.get(
            ChainState,
            CHAIN_STATE_ID,
        )

        # Chain state must exist even when there are no events.
        if chain_state is None:
            return {
                "is_valid": False,
                "total_records": len(events),
                "verified_records": 0,
                "first_invalid_sequence": None,
                "violation_type": "chain_state_missing",
                "message": "Chain state record is missing.",
            }

        if (
            chain_state.last_sequence_number < 0
            or not isinstance(chain_state.last_record_hash, str)
            or len(chain_state.last_record_hash) != 64
        ):
            return {
                "is_valid": False,
                "total_records": len(events),
                "verified_records": 0,
                "first_invalid_sequence": None,
                "violation_type": "chain_state_invalid",
                "message": "Chain state contains invalid values.",
            }

        expected_sequence = 1
        expected_previous_hash = GENESIS_HASH
        verified_records = 0

        for event in events:

            if event.sequence_number != expected_sequence:
                return {
                    "is_valid": False,
                    "total_records": len(events),
                    "verified_records": verified_records,
                    "first_invalid_sequence": expected_sequence,
                    "violation_type": "sequence_gap",
                    "message": (
                        "Sequence number is missing or inconsistent."
                    ),
                }

            if event.previous_hash != expected_previous_hash:
                return {
                    "is_valid": False,
                    "total_records": len(events),
                    "verified_records": verified_records,
                    "first_invalid_sequence": event.sequence_number,
                    "violation_type": "previous_hash_mismatch",
                    "message": (
                        "Previous hash does not match the expected hash."
                    ),
                }

            calculated_content_hash = generate_content_hash(
                event_id=event.id,
                event_type=event.event_type,
                actor_id=event.actor_id,
                resource_type=event.resource_type,
                resource_id=event.resource_id,
                payload=event.payload,
                event_timestamp=event.event_timestamp,
            )

            if calculated_content_hash != event.content_hash:
                return {
                    "is_valid": False,
                    "total_records": len(events),
                    "verified_records": verified_records,
                    "first_invalid_sequence": event.sequence_number,
                    "violation_type": "content_hash_mismatch",
                    "message": "Event content has been modified.",
                }

            calculated_record_hash = generate_record_hash(
                sequence_number=event.sequence_number,
                previous_hash=event.previous_hash,
                content_hash=calculated_content_hash,
            )

            if calculated_record_hash != event.record_hash:
                return {
                    "is_valid": False,
                    "total_records": len(events),
                    "verified_records": verified_records,
                    "first_invalid_sequence": event.sequence_number,
                    "violation_type": "record_hash_mismatch",
                    "message": (
                        "Record hash does not match the calculated hash."
                    ),
                }

            expected_previous_hash = calculated_record_hash
            expected_sequence += 1
            verified_records += 1

        actual_last_sequence = len(events)

        if chain_state.last_sequence_number != actual_last_sequence:
            return {
                "is_valid": False,
                "total_records": len(events),
                "verified_records": verified_records,
                "first_invalid_sequence": actual_last_sequence + 1,
                "violation_type": "chain_state_sequence_mismatch",
                "message": (
                    "Chain state sequence does not match audit records."
                ),
            }

        if chain_state.last_record_hash != expected_previous_hash:
            return {
                "is_valid": False,
                "total_records": len(events),
                "verified_records": verified_records,
                "first_invalid_sequence": None,
                "violation_type": "chain_state_hash_mismatch",
                "message": (
                    "Chain state hash does not match the verified chain."
                ),
            }

        return {
            "is_valid": True,
            "total_records": len(events),
            "verified_records": verified_records,
            "first_invalid_sequence": None,
            "violation_type": None,
            "message": "Audit hash chain is intact.",
        }