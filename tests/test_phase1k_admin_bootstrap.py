"""
Phase 1K Admin Bootstrap CLI & Role Promotion Unit Tests.
Uses isolated SQLite in-memory database (never touches production or staging).
"""
import uuid
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.alert import AuditLog
from app.models.user import Organization, User
from app.scripts.bootstrap_admin import AdminBootstrapError, promote_user_to_admin


@pytest.fixture
def sqlite_session():
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, future=True)
    with Session() as session:
        org = Organization(id=uuid.uuid4(), name="Sourabh Workspace", type="personal")
        session.add(org)
        session.flush()
        user = User(
            id=uuid.uuid4(),
            firebase_uid="lZwxW5EDFAc82j3kQjvyJkamZA53",
            email="prajapatsourabh2525@gmail.com",
            name="Sourabh",
            role="free",
            is_active=True,
            organization_id=org.id,
        )
        session.add(user)
        session.commit()
        yield session


def test_rejects_production_or_staging_environment(sqlite_session):
    for forbidden_env in ("production", "prod", "staging"):
        with pytest.raises(AdminBootstrapError, match="Refusing admin bootstrap"):
            promote_user_to_admin(
                sqlite_session,
                email="prajapatsourabh2525@gmail.com",
                environment=forbidden_env,
                db_url="sqlite:///:memory:",
                firebase_lookup_fn=lambda e: ("lZwxW5EDFAc82j3kQjvyJkamZA53", True, False),
            )


def test_rejects_remote_database_host(sqlite_session):
    with pytest.raises(AdminBootstrapError, match="non-local database host"):
        promote_user_to_admin(
            sqlite_session,
            email="prajapatsourabh2525@gmail.com",
            environment="development",
            db_url="postgresql+psycopg2://user:pass@prod-db.sitesecura.com:5432/scanly",
            firebase_lookup_fn=lambda e: ("lZwxW5EDFAc82j3kQjvyJkamZA53", True, False),
        )


def test_rejects_firebase_uid_mismatch(sqlite_session):
    with pytest.raises(AdminBootstrapError, match="firebase_uid mismatch"):
        promote_user_to_admin(
            sqlite_session,
            email="prajapatsourabh2525@gmail.com",
            environment="development",
            db_url="sqlite:///:memory:",
            firebase_lookup_fn=lambda e: ("DIFFERENT_UID", True, False),
        )


def test_promotes_user_idempotently_and_logs_audit(sqlite_session):
    res1 = promote_user_to_admin(
        sqlite_session,
        email="prajapatsourabh2525@gmail.com",
        expected_firebase_uid="lZwxW5EDFAc82j3kQjvyJkamZA53",
        environment="development",
        db_url="sqlite:///:memory:",
        firebase_lookup_fn=lambda e: ("lZwxW5EDFAc82j3kQjvyJkamZA53", True, False),
    )
    assert res1.changed is True
    assert res1.previous_role == "free"
    assert res1.new_role == "admin"

    # Idempotent re-run does not fail or create duplicate promotion mutation
    res2 = promote_user_to_admin(
        sqlite_session,
        email="prajapatsourabh2525@gmail.com",
        environment="development",
        db_url="sqlite:///:memory:",
        firebase_lookup_fn=lambda e: ("lZwxW5EDFAc82j3kQjvyJkamZA53", True, False),
    )
    assert res2.changed is False
    assert res2.previous_role == "admin"
    assert res2.new_role == "admin"

    logs = sqlite_session.execute(
        select(AuditLog).where(AuditLog.action == "ADMIN_ROLE_PROMOTED")
    ).scalars().all()
    assert len(logs) == 1
    assert logs[0].metadata_json["previous_role"] == "free"
    assert logs[0].metadata_json["new_role"] == "admin"
