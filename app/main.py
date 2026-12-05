from fastapi import FastAPI
from app.api.v1.health import router as health_router
from app.api.v1.audit import router as audit_router
from app.api.v1.compliance import router as compliance_router
from app.core.config import settings


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
)


app.include_router(
    health_router,
    prefix="/api/v1",
)

app.include_router(
    audit_router,
    prefix="/api/v1",
)

app.include_router(
    compliance_router,
    prefix="/api/v1",
)


@app.get("/")
def root():

    return {
        "message": "Welcome to Audit Log Service",
        "version": settings.APP_VERSION,
    }