# tests/integration/test_user_db.py
"""Integration tests for the User model against PostgreSQL."""
import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Calculation, User


def test_user_saved_and_loaded(db_session):
    """A user is stored and can be read back."""
    db_session.add(User(username="alice", email="alice@example.com"))
    db_session.commit()

    loaded = db_session.query(User).filter_by(username="alice").one()

    assert loaded.email == "alice@example.com"
    assert loaded.id is not None
    assert loaded.created_at is not None


def test_duplicate_username_rejected(db_session):
    """username is unique, so a second "alice" is rejected."""
    db_session.add(User(username="alice", email="alice1@example.com"))
    db_session.commit()

    db_session.add(User(username="alice", email="alice2@example.com"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_user_calculations_relationship(db_session, test_user):
    """user.calculations lists the user's saved calculations."""
    db_session.add(Calculation.create("addition", test_user.id, [2, 2]))
    db_session.commit()
    db_session.refresh(test_user)

    assert len(test_user.calculations) == 1
    assert test_user.calculations[0].result == 4