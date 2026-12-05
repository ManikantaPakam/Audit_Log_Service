from datetime import datetime, timezone
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import (
    CHAIN_STATE_ID,
    GENESIS_HASH,
)

from app.models.audit_event import AuditEvent
from app.models.audit_redaction_record import AuditRedactionRecord
from app.models.chain_state import ChainState

from app.services.hash_service import (
    generate_content_hash,
    generate_record_hash,
)

from app.services.redaction_service import RedactionService


SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


class ExportService:

    @staticmethod
    def create_export_bundle(
        db: Session,
        actor_id: str | None = None,
        resource_id: str | None = None,
    ) -> dict[str, Any]:

        # Exactly one export filter is required.
        if bool(actor_id) == bool(resource_id):
            raise ValueError(
                "Provide exactly one filter: actorId or resourceId."
            )

        # Load all events in sequence order.
        all_events = db.scalars(
            select(AuditEvent).order_by(
                AuditEvent.sequence_number.asc()
            )
        ).all()

        # Select requested events.
        if actor_id:
            selected_events = [
                event
                for event in all_events
                if event.actor_id == actor_id
            ]

            export_filter = {"actorId": actor_id}

        else:
            selected_events = [
                event
                for event in all_events
                if event.resource_id == resource_id
            ]

            export_filter = {"resourceId": resource_id}

        # Apply redaction overlay to exported event data.
        redacted_events = RedactionService.apply_redactions(
            db=db,
            events=selected_events,
        )

        # Load redaction metadata for selected events.
        selected_sequences = [
            event.sequence_number
            for event in selected_events
        ]

        if selected_sequences:
            redaction_records = db.scalars(
                select(AuditRedactionRecord)
                .where(
                    AuditRedactionRecord.sequence_number.in_(
                        selected_sequences
                    )
                )
                .order_by(
                    AuditRedactionRecord.created_at.asc()
                )
            ).all()
        else:
            redaction_records = []

        redactions_by_sequence: dict[int, list] = {}

        for record in redaction_records:
            redactions_by_sequence.setdefault(
                record.sequence_number,
                [],
            ).append(
                {
                    "id": str(record.id),
                    "redactedFields": record.redacted_fields,
                    "reason": record.reason,
                    "redactedBy": record.redacted_by,
                    "createdAt": record.created_at.isoformat(),
                }
            )

        # Build exported event section.
        export_events = []

        for event in redacted_events:
            sequence_number = event["sequence_number"]

            export_events.append(
                {
                    "id": str(event["id"]),
                    "sequenceNumber": sequence_number,
                    "eventType": event["event_type"],
                    "actorId": event["actor_id"],
                    "resourceType": event["resource_type"],
                    "resourceId": event["resource_id"],
                    "payload": event["payload"],
                    "eventTimestamp": (
                        event["event_timestamp"].isoformat()
                    ),
                    "contentHash": event["content_hash"],
                    "previousHash": event["previous_hash"],
                    "recordHash": event["record_hash"],
                    "redactions": redactions_by_sequence.get(
                        sequence_number,
                        [],
                    ),
                }
            )

        # Include hash-only proof for the complete global chain.
        # Unrelated event payloads are intentionally excluded.
        chain_proof = [
            {
                "sequenceNumber": event.sequence_number,
                "previousHash": event.previous_hash,
                "contentHash": event.content_hash,
                "recordHash": event.record_hash,
            }
            for event in all_events
        ]

        chain_state = db.get(
            ChainState,
            CHAIN_STATE_ID,
        )

        if chain_state is None:
            raise RuntimeError(
                "Chain state is missing. Cannot create export bundle."
            )

        return {
            "bundleVersion": "1.0",
            "exportedAt": datetime.now(timezone.utc).isoformat(),
            "exportFilter": export_filter,
            "totalEvents": len(export_events),
            "events": export_events,
            "chainProof": chain_proof,
            "chainState": {
                "lastSequenceNumber": (
                    chain_state.last_sequence_number
                ),
                "lastRecordHash": chain_state.last_record_hash,
            },
            "verificationScope": {
                "chainContinuity": (
                    "All sequence numbers and hash links are included."
                ),
                "selectedEventContents": (
                    "Unredacted selected event payloads can be "
                    "rehashed independently."
                ),
                "redactedEventContents": (
                    "Content hash recalculation is skipped when "
                    "payload fields have been masked."
                ),
                "unselectedEventContents": (
                    "Payloads are intentionally excluded. Their "
                    "content hashes are trusted as hash-chain inputs."
                ),
            },
        }

    @staticmethod
    def _is_valid_hash(value: Any) -> bool:
        """Check whether a value is a SHA-256 hexadecimal digest."""

        return (
            isinstance(value, str)
            and SHA256_PATTERN.fullmatch(value) is not None
        )

    @staticmethod
    def _invalid_result(
        total_records: int,
        verified_records: int,
        sequence_number: int | None,
        violation_type: str,
        message: str,
        verified_contents: int = 0,
        skipped_redacted_contents: int = 0,
    ) -> dict[str, Any]:

        return {
            "isValid": False,
            "totalProofRecords": total_records,
            "verifiedProofRecords": verified_records,
            "verifiedEventContents": verified_contents,
            "skippedRedactedEventContents": skipped_redacted_contents,
            "firstInvalidSequence": sequence_number,
            "violationType": violation_type,
            "message": message,
        }

    @staticmethod
    def verify_export_bundle(
        bundle: dict[str, Any],
    ) -> dict[str, Any]:

        # -------------------------------------------------
        # 1. Validate top-level bundle structure.
        # -------------------------------------------------

        if not isinstance(bundle, dict):
            raise ValueError("Export bundle must be a JSON object.")

        proof_records = bundle.get("chainProof")
        events = bundle.get("events")
        chain_state = bundle.get("chainState")
        export_filter = bundle.get("exportFilter")
        total_events = bundle.get("totalEvents")

        if not isinstance(proof_records, list):
            raise ValueError("chainProof must be a list.")

        if not isinstance(events, list):
            raise ValueError("events must be a list.")

        if not isinstance(chain_state, dict):
            raise ValueError("chainState must be an object.")

        if not isinstance(export_filter, dict):
            raise ValueError("exportFilter must be an object.")

        if (
            isinstance(total_events, bool)
            or not isinstance(total_events, int)
            or total_events < 0
        ):
            raise ValueError("totalEvents must be a non-negative integer.")

        if total_events != len(events):
            return ExportService._invalid_result(
                len(proof_records),
                0,
                None,
                "total_events_mismatch",
                "totalEvents does not match the exported events count.",
            )

        # Exactly one non-empty export filter is required.
        valid_filter_keys = {"actorId", "resourceId"}

        if (
            len(export_filter) != 1
            or not set(export_filter).issubset(valid_filter_keys)
            or not isinstance(next(iter(export_filter.values())), str)
            or not next(iter(export_filter.values())).strip()
        ):
            raise ValueError(
                "exportFilter must contain exactly one non-empty "
                "actorId or resourceId."
            )

        # -------------------------------------------------
        # 2. Validate chain state structure.
        # -------------------------------------------------

        last_sequence = chain_state.get("lastSequenceNumber")
        last_record_hash = chain_state.get("lastRecordHash")

        if (
            isinstance(last_sequence, bool)
            or not isinstance(last_sequence, int)
            or last_sequence < 0
        ):
            raise ValueError(
                "chainState.lastSequenceNumber must be "
                "a non-negative integer."
            )

        if not ExportService._is_valid_hash(last_record_hash):
            raise ValueError(
                "chainState.lastRecordHash must be a valid SHA-256 hash."
            )

        # -------------------------------------------------
        # 3. Verify complete hash-chain structure.
        # -------------------------------------------------

        expected_sequence = 1
        expected_previous_hash = GENESIS_HASH

        verified_records = 0
        proof_by_sequence = {}

        for record in proof_records:

            if not isinstance(record, dict):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    expected_sequence,
                    "invalid_proof_record",
                    "Every chain proof record must be an object.",
                )

            sequence_number = record.get("sequenceNumber")
            previous_hash = record.get("previousHash")
            content_hash = record.get("contentHash")
            record_hash = record.get("recordHash")

            if (
                isinstance(sequence_number, bool)
                or not isinstance(sequence_number, int)
                or sequence_number < 1
            ):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    expected_sequence,
                    "invalid_sequence_number",
                    "Chain proof contains an invalid sequence number.",
                )

            if sequence_number != expected_sequence:
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "sequence_gap",
                    "Export chain proof has a sequence gap.",
                )

            if previous_hash != expected_previous_hash:
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "previous_hash_mismatch",
                    "Previous hash does not match.",
                )

            if not ExportService._is_valid_hash(previous_hash):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "invalid_previous_hash",
                    "Previous hash is not a valid SHA-256 hash.",
                )

            if not ExportService._is_valid_hash(content_hash):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "invalid_content_hash",
                    "Content hash is not a valid SHA-256 hash.",
                )

            if not ExportService._is_valid_hash(record_hash):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "invalid_record_hash",
                    "Record hash is not a valid SHA-256 hash.",
                )

            calculated_record_hash = generate_record_hash(
                sequence_number=sequence_number,
                previous_hash=previous_hash,
                content_hash=content_hash,
            )

            if calculated_record_hash != record_hash:
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "record_hash_mismatch",
                    "Record hash calculation failed.",
                )

            proof_by_sequence[sequence_number] = record

            expected_previous_hash = record_hash
            expected_sequence += 1
            verified_records += 1

        # -------------------------------------------------
        # 4. Verify chain state against the complete proof.
        # -------------------------------------------------

        expected_last_sequence = len(proof_records)

        if last_sequence != expected_last_sequence:
            return ExportService._invalid_result(
                len(proof_records),
                verified_records,
                None,
                "chain_state_sequence_mismatch",
                "Chain state sequence does not match proof.",
            )

        if last_record_hash != expected_previous_hash:
            return ExportService._invalid_result(
                len(proof_records),
                verified_records,
                None,
                "chain_state_hash_mismatch",
                "Chain state hash does not match proof.",
            )

        # -------------------------------------------------
        # 5. Verify selected event structure and contents.
        # -------------------------------------------------

        verified_contents = 0
        skipped_redacted_contents = 0
        seen_sequences = set()

        for event in events:

            if not isinstance(event, dict):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    None,
                    "invalid_export_event",
                    "Every exported event must be an object.",
                    verified_contents,
                    skipped_redacted_contents,
                )

            sequence_number = event.get("sequenceNumber")

            if (
                isinstance(sequence_number, bool)
                or not isinstance(sequence_number, int)
                or sequence_number < 1
            ):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    None,
                    "invalid_event_sequence",
                    "Exported event contains an invalid sequence number.",
                    verified_contents,
                    skipped_redacted_contents,
                )

            if sequence_number in seen_sequences:
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "duplicate_export_event",
                    "Export contains a duplicate event sequence number.",
                    verified_contents,
                    skipped_redacted_contents,
                )

            seen_sequences.add(sequence_number)

            proof_record = proof_by_sequence.get(sequence_number)

            if proof_record is None:
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "event_missing_from_chain_proof",
                    "Exported event is missing from chain proof.",
                    verified_contents,
                    skipped_redacted_contents,
                )

            # Validate event hash fields against the chain proof.
            if (
                event.get("contentHash")
                != proof_record.get("contentHash")
                or event.get("recordHash")
                != proof_record.get("recordHash")
                or event.get("previousHash")
                != proof_record.get("previousHash")
            ):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "event_proof_mismatch",
                    "Exported event hash fields do not match proof.",
                    verified_contents,
                    skipped_redacted_contents,
                )

            # Validate that the event belongs to the requested filter.
            if (
                "actorId" in export_filter
                and event.get("actorId") != export_filter["actorId"]
            ):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "export_filter_mismatch",
                    "Exported event does not match actorId filter.",
                    verified_contents,
                    skipped_redacted_contents,
                )

            if (
                "resourceId" in export_filter
                and event.get("resourceId") != export_filter["resourceId"]
            ):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "export_filter_mismatch",
                    "Exported event does not match resourceId filter.",
                    verified_contents,
                    skipped_redacted_contents,
                )

            redactions = event.get("redactions", [])

            if not isinstance(redactions, list):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "invalid_redactions",
                    "Event redactions must be a list.",
                    verified_contents,
                    skipped_redacted_contents,
                )

            if any(not isinstance(item, dict) for item in redactions):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "invalid_redaction_record",
                    "Every redaction metadata entry must be an object.",
                    verified_contents,
                    skipped_redacted_contents,
                )

            # Redacted payload cannot reproduce its original hash.
            if redactions:
                skipped_redacted_contents += 1
                continue

            # Validate fields needed for content hash calculation.
            required_fields = (
                "id",
                "eventType",
                "actorId",
                "resourceType",
                "resourceId",
                "payload",
                "eventTimestamp",
            )

            if any(field not in event for field in required_fields):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "missing_event_field",
                    "Exported event is missing a required field.",
                    verified_contents,
                    skipped_redacted_contents,
                )

            if not isinstance(event["payload"], dict):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "invalid_event_payload",
                    "Exported event payload must be an object.",
                    verified_contents,
                    skipped_redacted_contents,
                )

            try:
                event_timestamp = datetime.fromisoformat(
                    event["eventTimestamp"]
                )

                calculated_content_hash = generate_content_hash(
                    event_id=event["id"],
                    event_type=event["eventType"],
                    actor_id=event["actorId"],
                    resource_type=event["resourceType"],
                    resource_id=event["resourceId"],
                    payload=event["payload"],
                    event_timestamp=event_timestamp,
                )

            except (TypeError, ValueError, KeyError):
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "invalid_event_content",
                    "Exported event contains invalid content or timestamp.",
                    verified_contents,
                    skipped_redacted_contents,
                )

            if calculated_content_hash != event["contentHash"]:
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "content_hash_mismatch",
                    "Exported event content hash is invalid.",
                    verified_contents,
                    skipped_redacted_contents,
                )

            verified_contents += 1

        # -------------------------------------------------
        # 6. Return successful verification result.
        # -------------------------------------------------

        return {
            "isValid": True,
            "totalProofRecords": len(proof_records),
            "verifiedProofRecords": verified_records,
            "verifiedEventContents": verified_contents,
            "skippedRedactedEventContents": skipped_redacted_contents,
            "firstInvalidSequence": None,
            "violationType": None,
            "message": "Export bundle hash proof is valid.",
        }