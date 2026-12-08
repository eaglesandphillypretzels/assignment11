# tests/integration/conftest.py
"""Database fixtures for integration tests that use a real PostgreSQL database."""
import os
import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import User  # importing the models registers their tables on Base

# CI sets DATABASE_URL; locally this defaults to the docker-compose "db" service (port 5433)
TEST_DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/fastapi_db"
)


@pytest.fixture(scope="session")
def db_engine():
    """Create all tables once for the whole test run, and drop them at the end."""
    engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def db_session(db_engine):
    """Give each test a session inside a transaction that is rolled back afterwards."""
    connection = db_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield session
    session.close()
    transaction.rollback()  # undo everything this test wrote
    connection.close()


@pytest.fixture
def test_user(db_session):
    """A saved user with a random name, for tests that need a valid user_id."""
    suffix = uuid.uuid4().hex[:8]
    user = User(username=f"user_{suffix}", email=f"user_{suffix}@example.com")
    db_session.add(user)
    db_session.commit()
    return user