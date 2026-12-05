from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.validators import validate_timezone_aware
from app.core.database import get_db
from app.schemas.compliance import (
    ComplianceAccessReportResponse,
)
from app.services.compliance_service import ComplianceService


router = APIRouter(
    prefix="/compliance",
    tags=["Compliance Reporting"],
)


@router.get(
    "/reports/access",
    response_model=ComplianceAccessReportResponse,
)
def get_account_access_report(
    from_timestamp: datetime | None = Query(
        default=None,
        alias="from",
    ),
    to_timestamp: datetime | None = Query(
        default=None,
        alias="to",
    ),
    actor_id: str | None = Query(
        default=None,
        alias="actorId",
    ),
    resource_id: str | None = Query(
        default=None,
        alias="resourceId",
    ),
    event_type: str | None = Query(
        default=None,
        alias="eventType",
    ),
    status_filter: str | None = Query(
        default=None,
        alias="status",
    ),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    allowed_statuses = {
        "SUCCESS",
        "DENIED",
        "UNKNOWN",
    }

    if status_filter:
        status_filter = status_filter.strip().upper()

        if status_filter not in allowed_statuses:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Invalid status. Allowed values: "
                    "SUCCESS, DENIED, UNKNOWN."
                ),
            )

    try:
        validate_timezone_aware(from_timestamp, "from")
        validate_timezone_aware(to_timestamp, "to")
        return ComplianceService.generate_access_report(
            db=db,
            from_timestamp=from_timestamp,
            to_timestamp=to_timestamp,
            actor_id=actor_id,
            resource_id=resource_id,
            event_type=event_type,
            status=status_filter,
            limit=limit,
            offset=offset,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )