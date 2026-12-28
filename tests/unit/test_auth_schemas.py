
import pytest
from pydantic import ValidationError

from app.schemas.auth import RegisterRequest, LoginRequest


def test_register_rejects_short_password():
    with pytest.raises(ValidationError):
        RegisterRequest(
            name="Rakib",
            email="rakib@example.com",
            password="short",
        )


def test_register_rejects_invalid_email():
    with pytest.raises(ValidationError):
        RegisterRequest(
            name="Rakib",
            email="invalid-email",
            password="StrongPass123",
        )


def test_register_normalizes_name_and_email():
    user = RegisterRequest(
        name="  Rakib  ",
        email="RAKIB@EXAMPLE.COM",
        password="StrongPass123",
    )

    assert user.name == "Rakib"
    assert user.email == "rakib@example.com"


def test_login_normalizes_email():
    login = LoginRequest(
        email="RAKIB@EXAMPLE.COM",
        password="StrongPass123",
    )

    assert login.email == "rakib@example.com"


def test_login_rejects_empty_password():
    with pytest.raises(ValidationError):
        LoginRequest(
            email="rakib@example.com",
            password="",
        )
