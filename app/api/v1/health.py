from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db


router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check():

    return {
        "status": "healthy",
        "message": "Audit Log Service is running",
    }


@router.get("/health/db")
def database_health_check(
    db: Session = Depends(get_db),
):

    try:
        db.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
        }

    except Exception as exc:

        raise HTTPException(
            status_code=503,
            detail="Database connection failed",
        ) from exc