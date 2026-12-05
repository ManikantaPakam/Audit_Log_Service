from datetime import datetime, timezone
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

            export_filter = {
                "actorId": actor_id,
            }

        else:
            selected_events = [
                event
                for event in all_events
                if event.resource_id == resource_id
            ]

            export_filter = {
                "resourceId": resource_id,
            }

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

        # Build event section.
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
        # This avoids exposing unrelated event payloads.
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
    def verify_export_bundle(
        bundle: dict[str, Any],
    ) -> dict[str, Any]:

        proof_records = bundle.get("chainProof", [])
        events = bundle.get("events", [])
        chain_state = bundle.get("chainState", {})

        if not isinstance(proof_records, list):
            raise ValueError("chainProof must be a list.")

        if not isinstance(events, list):
            raise ValueError("events must be a list.")

        expected_sequence = 1
        expected_previous_hash = GENESIS_HASH

        verified_records = 0

        proof_by_sequence = {}

        # Verify the complete hash-link structure.
        for record in proof_records:

            sequence_number = record.get("sequenceNumber")
            previous_hash = record.get("previousHash")
            content_hash = record.get("contentHash")
            record_hash = record.get("recordHash")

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

        # Verify chain state against the proof.
        expected_last_sequence = len(proof_records)

        if (
            chain_state.get("lastSequenceNumber")
            != expected_last_sequence
        ):
            return ExportService._invalid_result(
                len(proof_records),
                verified_records,
                None,
                "chain_state_sequence_mismatch",
                "Chain state sequence does not match proof.",
            )

        if (
            chain_state.get("lastRecordHash")
            != expected_previous_hash
        ):
            return ExportService._invalid_result(
                len(proof_records),
                verified_records,
                None,
                "chain_state_hash_mismatch",
                "Chain state hash does not match proof.",
            )

        verified_contents = 0
        skipped_redacted_contents = 0

        # Verify selected event content.
        for event in events:

            sequence_number = event.get("sequenceNumber")

            proof_record = proof_by_sequence.get(
                sequence_number
            )

            if proof_record is None:
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "event_missing_from_chain_proof",
                    "Exported event is missing from chain proof.",
                )

            # Ensure event hash fields match proof.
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
                )

            # Redacted payload cannot reproduce its original hash.
            if event.get("redactions"):

                skipped_redacted_contents += 1
                continue

            calculated_content_hash = generate_content_hash(
                event_id=event["id"],
                event_type=event["eventType"],
                actor_id=event["actorId"],
                resource_type=event["resourceType"],
                resource_id=event["resourceId"],
                payload=event["payload"],
                event_timestamp=datetime.fromisoformat(
                    event["eventTimestamp"]
                ),
            )

            if calculated_content_hash != event["contentHash"]:
                return ExportService._invalid_result(
                    len(proof_records),
                    verified_records,
                    sequence_number,
                    "content_hash_mismatch",
                    "Exported event content hash is invalid.",
                )

            verified_contents += 1

        return {
            "isValid": True,
            "totalProofRecords": len(proof_records),
            "verifiedProofRecords": verified_records,
            "verifiedEventContents": verified_contents,
            "skippedRedactedEventContents": skipped_redacted_contents,
            "firstInvalidSequence": None,
            "violationType": None,
            "message": (
                "Export bundle hash proof is valid."
            ),
        }

    @staticmethod
    def _invalid_result(
        total_records: int,
        verified_records: int,
        sequence_number: int | None,
        violation_type: str,
        message: str,
    ) -> dict[str, Any]:

        return {
            "isValid": False,
            "totalProofRecords": total_records,
            "verifiedProofRecords": verified_records,
            "verifiedEventContents": 0,
            "skippedRedactedEventContents": 0,
            "firstInvalidSequence": sequence_number,
            "violationType": violation_type,
            "message": message,
        }