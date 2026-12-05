import pytest

from fastapi.testclient import TestClient

from sqlalchemy import create_engine, delete
from sqlalchemy.orm import sessionmaker
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.core.database import Base, get_db

from app.main import app

from app.models.audit_event import AuditEvent
from app.models.audit_event_lifecycle import AuditEventLifecycle
from app.models.audit_redaction_record import AuditRedactionRecord
from app.models.chain_state import ChainState

from app.core.constants import (
    CHAIN_STATE_ID,
    GENESIS_HASH,
)


if not settings.TEST_DATABASE_URL:
    raise RuntimeError(
        "TEST_DATABASE_URL is missing. "
        "Configure it in your .env file."
    )


test_url = make_url(settings.TEST_DATABASE_URL)

if not test_url.database or not test_url.database.endswith("_test_db"):
    raise RuntimeError(
        "Tests must use a dedicated database ending with '_test_db'."
    )


test_engine = create_engine(
    settings.TEST_DATABASE_URL,
    pool_pre_ping=True,
)

TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autoflush=False,
    expire_on_commit=False,
)


@pytest.fixture(scope="session", autouse=True)
def create_test_tables():

    Base.metadata.create_all(bind=test_engine)

    yield

    Base.metadata.drop_all(bind=test_engine)

    test_engine.dispose()


@pytest.fixture()
def db_session():

    db = TestingSessionLocal()

    try:
        # Delete redaction records first.
        db.execute(delete(AuditRedactionRecord))

        # Delete lifecycle records.
        db.execute(delete(AuditEventLifecycle))

        # Delete audit events.
        db.execute(delete(AuditEvent))

        # Reset chain state.
        db.execute(delete(ChainState))

        initial_chain_state = ChainState(
            id=CHAIN_STATE_ID,
            last_sequence_number=0,
            last_record_hash=GENESIS_HASH,
        )

        db.add(initial_chain_state)

        db.commit()

        yield db

    finally:
        db.close()


@pytest.fixture()
def client(db_session):

    def override_get_db():

        db = TestingSessionLocal()

        try:
            yield db

        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()