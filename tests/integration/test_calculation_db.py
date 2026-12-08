# tests/integration/test_calculation_db.py
"""Integration tests: save calculations to PostgreSQL and read them back."""
import uuid

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.models import Calculation, Addition, Subtraction, Multiplication, Division
from app.schemas import CalculationCreate, CalculationRead


@pytest.mark.parametrize(
    "calc_type, inputs, expected_class, expected_result",
    [
        ("addition", [1, 2, 3], Addition, 6),
        ("subtraction", [10, 3, 2], Subtraction, 5),
        ("multiplication", [2, 3, 4], Multiplication, 24),
        ("division", [100, 2, 5], Division, 10),
    ],
)
def test_calculation_saved_and_loaded(
    db_session, test_user, calc_type, inputs, expected_class, expected_result
):
    """Each type is stored with the right type, inputs and result, and loads back as its subclass."""
    calc = Calculation.create(calc_type, test_user.id, inputs)
    db_session.add(calc)
    db_session.commit()  # commit() also clears cached values, so the query below reads PostgreSQL

    loaded = db_session.query(Calculation).filter_by(id=calc.id).one()

    assert isinstance(loaded, expected_class)
    assert loaded.type == calc_type
    assert loaded.inputs == inputs
    assert loaded.result == expected_result
    assert loaded.user_id == test_user.id
    assert loaded.created_at is not None


def test_validated_data_saved_and_read(db_session, test_user):
    """Data that passes CalculationCreate is saved, then serialized with CalculationRead."""
    data = CalculationCreate(type="Division", inputs=[9, 3], user_id=test_user.id)
    calc = Calculation.create(data.type.value, data.user_id, data.inputs)
    db_session.add(calc)
    db_session.commit()

    read = CalculationRead.model_validate(calc)

    assert read.id == calc.id
    assert read.type == "division"
    assert read.result == 3.0


def test_invalid_type_rejected_before_database():
    """An unknown type never gets past the schema."""
    with pytest.raises(ValidationError):
        CalculationCreate(type="modulus", inputs=[1, 2], user_id=uuid.uuid4())


def test_divide_by_zero_never_saved(db_session, test_user):
    """The factory fails fast, so no row is written."""
    with pytest.raises(ValueError):
        Calculation.create("division", test_user.id, [10, 0])
    assert db_session.query(Calculation).count() == 0


def test_missing_user_id_raises_integrity_error(db_session):
    """user_id is NOT NULL, so PostgreSQL rejects the row at commit."""
    calc = Addition(inputs=[1, 2])
    calc.result = calc.get_result()
    db_session.add(calc)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_unknown_user_id_raises_integrity_error(db_session):
    """user_id must match a real user (foreign key)."""
    calc = Calculation.create("addition", uuid.uuid4(), [1, 2])
    db_session.add(calc)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_deleting_user_deletes_calculations(db_session, test_user):
    """Deleting a user cascades to their calculations."""
    db_session.add(Calculation.create("addition", test_user.id, [1, 2]))
    db_session.add(Calculation.create("multiplication", test_user.id, [3, 4]))
    db_session.commit()
    assert db_session.query(Calculation).count() == 2

    db_session.delete(test_user)
    db_session.commit()
    assert db_session.query(Calculation).count() == 0