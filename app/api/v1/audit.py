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

from app.services.audit_service import AuditService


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
        event = AuditService.create_event(
            db=db,
            event_data=event_data,
        )

        return event

    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        )


@router.get(
    "/events",
    response_model=AuditEventListResponse,
)
def get_audit_events(
    actor_id: str | None = Query(default=None, alias="actorId"),
    resource_type: str | None = Query(
        default=None,
        alias="resourceType",
    ),
    resource_id: str | None = Query(
        default=None,
        alias="resourceId",
    ),
    event_type: str | None = Query(
        default=None,
        alias="eventType",
    ),
    from_timestamp: datetime | None = Query(
        default=None,
        alias="from",
    ),
    to_timestamp: datetime | None = Query(
        default=None,
        alias="to",
    ),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):

    if (
        from_timestamp
        and to_timestamp
        and from_timestamp > to_timestamp
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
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

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "events": events,
    }


@router.get(
    "/verify",
    response_model=AuditVerificationResponse,
)
def verify_audit_chain(
    db: Session = Depends(get_db),
):

    result = AuditService.verify_chain(db)

    return result