from datetime import datetime
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.schemas.audit import (
    AuditEventCreate,
    AuditEventResponse,
    AuditEventListResponse,
    AuditVerificationResponse,
)
from app.schemas.retention import RetentionArchiveResponse
from app.schemas.redaction import (
    RedactionCreate,
    RedactionResponse,
)
from app.services.audit_service import AuditService
from app.services.retention_service import archive_expired_events
from app.services.redaction_service import RedactionService
from app.schemas.export import (
    ExportBundleResponse,
    ExportBundleVerificationRequest,
    ExportBundleVerificationResponse,
)
from app.core.validators import validate_timezone_aware
from app.services.export_service import ExportService


router = APIRouter(
    prefix="/audit",
    tags=["Audit"],
)


@router.post(
    "/events",
    response_model=AuditEventResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_audit_event(
    event_data: AuditEventCreate,
    db: Session = Depends(get_db),
):
    try:
        return AuditService.create_event(
            db=db,
            event_data=event_data,
        )

    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


@router.get(
    "/events",
    response_model=AuditEventListResponse,
)
def get_audit_events(
    actor_id: str | None = Query(default=None, alias="actorId"),
    resource_type: str | None = Query(default=None, alias="resourceType"),
    resource_id: str | None = Query(default=None, alias="resourceId"),
    event_type: str | None = Query(default=None, alias="eventType"),
    from_timestamp: datetime | None = Query(default=None, alias="from"),
    to_timestamp: datetime | None = Query(default=None, alias="to"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):

    try:
        validate_timezone_aware(from_timestamp, "from")
        validate_timezone_aware(to_timestamp, "to")

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    if (
        from_timestamp is not None
        and to_timestamp is not None
        and from_timestamp > to_timestamp
    ):
        raise HTTPException(
            status_code=400,
            detail="'from' timestamp must be before 'to' timestamp.",
        )

    events, total = AuditService.get_events(
        db=db,
        actor_id=actor_id,
        resource_type=resource_type,
        resource_id=resource_id,
        event_type=event_type,
        from_timestamp=from_timestamp,
        to_timestamp=to_timestamp,
        limit=limit,
        offset=offset,
    )

    # Apply redaction overlay only to API response data.
    redacted_events = RedactionService.apply_redactions(
        db=db,
        events=events,
    )

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "events": redacted_events,
    }


@router.post(
    "/events/{sequence_number}/redactions",
    response_model=RedactionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_event_redaction(
    sequence_number: int,
    request: RedactionCreate,
    db: Session = Depends(get_db),
):

    try:
        return RedactionService.create_redaction(
            db=db,
            sequence_number=sequence_number,
            request=request,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to create redaction record.",
        )


@router.get(
    "/verify",
    response_model=AuditVerificationResponse,
)
def verify_audit_chain(
    db: Session = Depends(get_db),
):
    return AuditService.verify_chain(db)


@router.post(
    "/retention/archive",
    response_model=RetentionArchiveResponse,
)
def archive_audit_events(
    db: Session = Depends(get_db),
):

    try:
        result = archive_expired_events(db)

        if result["archived_count"] == 0:
            message = "No expired audit events found."
        else:
            message = (
                f"Successfully archived "
                f"{result['archived_count']} audit events."
            )

        return {
            **result,
            "message": message,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to archive audit events.",
        )


@router.get(
    "/export",
    response_model=ExportBundleResponse,
)
def export_audit_events(
    actor_id: str | None = Query(
        default=None,
        alias="actorId",
    ),
    resource_id: str | None = Query(
        default=None,
        alias="resourceId",
    ),
    db: Session = Depends(get_db),
):

    try:
        return ExportService.create_export_bundle(
            db=db,
            actor_id=actor_id,
            resource_id=resource_id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


@router.post(
    "/export/verify",
    response_model=ExportBundleVerificationResponse,
)
def verify_export_bundle(
    request: ExportBundleVerificationRequest,
):

    try:
        return ExportService.verify_export_bundle(
            bundle=request.bundle,
        )

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid export bundle: {str(exc)}",
        )