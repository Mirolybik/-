"""Тесты пользовательской модели users.User."""

from django.contrib.auth import get_user_model
from django.conf import settings

User = get_user_model()


def test_custom_user_model_is_used():
    """В проекте подключена собственная модель пользователя."""
    assert settings.AUTH_USER_MODEL == "users.User"


def test_user_creation(user):
    """Проверяет создание пользователя."""
    assert user.pk is not None
    assert user.username == "test_user"
    assert user.email == "test_user@example.com"
    assert user.name == "Тестовый пользователь"


def test_user_password_is_hashed(user):
    """Пароль хранится в хешированном виде и проверяется штатно."""
    assert user.password != "test_password123"
    assert user.check_password("test_password123")
    assert not user.check_password("wrong_password")


def test_user_str_prefers_name(user):
    """Строковое представление использует имя для отображения."""
    assert str(user) == user.name


def test_user_str_falls_back_to_username(db):
    """При пустом name используется username."""
    user = User.objects.create_user(
        username="no_name",
        password="test_password123",
        name="",
    )
    assert str(user) == "no_name"
