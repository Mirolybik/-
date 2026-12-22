"""Тесты представлений пользовательской подсистемы."""

from django.contrib.auth import get_user_model
from django.urls import reverse

User = get_user_model()


def test_login_page_opens(client, db):
    """Проверяет открытие страницы входа."""
    response = client.get(reverse("users:login"))

    assert response.status_code == 200
    assert "registration/login.html" in [
        template.name for template in response.templates
    ]


def test_user_can_login(client, user):
    """Проверяет успешный вход с корректными данными."""
    response = client.post(
        reverse("users:login"),
        {
            "username": user.username,
            "password": "test_password123",
        },
    )

    assert response.status_code == 302
    assert response.wsgi_request.user.is_authenticated


def test_user_cannot_login_with_wrong_password(client, user):
    """Проверяет отказ во входе при неправильном пароле."""
    response = client.post(
        reverse("users:login"),
        {
            "username": user.username,
            "password": "wrong_password",
        },
    )

    assert response.status_code == 200
    assert not response.wsgi_request.user.is_authenticated


def test_authenticated_user_is_redirected_from_login(
    authenticated_client, user
):
    """Повторный вход уже авторизованного пользователя перенаправляет."""
    response = authenticated_client.get(reverse("users:login"))

    assert response.status_code == 302


def test_user_can_logout(authenticated_client):
    """Проверяет выход из системы через POST."""
    response = authenticated_client.post(reverse("users:logout"))

    assert response.status_code == 302
    assert not response.wsgi_request.user.is_authenticated


def test_profile_page_opens(authenticated_client):
    """Проверяет открытие страницы профиля."""
    response = authenticated_client.get(reverse("users:profile"))

    assert response.status_code == 200


def test_profile_page_contains_current_user(
    authenticated_client, user
):
    """В профиль передаётся именно текущий пользователь."""
    response = authenticated_client.get(reverse("users:profile"))

    assert response.status_code == 200
    assert response.context["form"].instance == user


def test_user_can_update_profile(authenticated_client, user):
    """Проверяет сохранение имени и email без изменения username."""
    response = authenticated_client.post(
        reverse("users:profile"),
        {
            "name": "Обновлённое имя",
            "email": "updated@example.com",
        },
    )

    assert response.status_code == 302

    user.refresh_from_db()
    assert user.name == "Обновлённое имя"
    assert user.email == "updated@example.com"
    assert user.username == "test_user"


def test_profile_update_ignores_username_field(
    authenticated_client, user
):
    """Поле username из POST не меняет логин."""
    authenticated_client.post(
        reverse("users:profile"),
        {
            "username": "hacked",
            "name": "Имя",
            "email": "mail@example.com",
        },
    )

    user.refresh_from_db()
    assert user.username == "test_user"


def test_anonymous_user_is_redirected_from_profile(client):
    """Неавторизованный посетитель не открывает профиль."""
    response = client.get(reverse("users:profile"))

    assert response.status_code == 302
    assert response.url.startswith(reverse("users:login"))


def test_register_page_opens(client, db):
    """Проверяет открытие страницы регистрации."""
    response = client.get(reverse("users:register"))

    assert response.status_code == 200
    for field in ("username", "name", "email", "password1", "password2"):
        assert field in response.context["form"].fields


def test_register_creates_user(client, db):
    """Регистрация создаёт пользователя с хешированным паролем."""
    response = client.post(
        reverse("users:register"),
        {
            "username": "registered_user",
            "name": "Зарегистрированный",
            "email": "registered@example.com",
            "password1": "StrongPassword123!",
            "password2": "StrongPassword123!",
        },
    )

    assert response.status_code == 302
    saved = User.objects.get(username="registered_user")
    assert saved.check_password("StrongPassword123!")
    assert saved.password != "StrongPassword123!"


def test_password_change_updates_password(authenticated_client, user):
    """Пользователь может сменить собственный пароль."""
    response = authenticated_client.post(
        reverse("users:password_change"),
        {
            "old_password": "test_password123",
            "new_password1": "NewStrongPassword456!",
            "new_password2": "NewStrongPassword456!",
        },
    )

    assert response.status_code == 302
    user.refresh_from_db()
    assert user.check_password("NewStrongPassword456!")
