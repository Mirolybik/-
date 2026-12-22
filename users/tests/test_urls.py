"""Тесты маршрутов пользовательской подсистемы."""

from django.urls import reverse


def test_login_url():
    assert reverse("users:login") == "/accounts/login/"


def test_logout_url():
    assert reverse("users:logout") == "/accounts/logout/"


def test_register_url():
    assert reverse("users:register") == "/accounts/register/"


def test_register_done_url():
    assert reverse("users:register_done") == "/accounts/register/done/"


def test_profile_url():
    assert reverse("users:profile") == "/accounts/profile/"


def test_password_change_url():
    assert reverse("users:password_change") == "/accounts/password-change/"


def test_password_change_done_url():
    assert (
        reverse("users:password_change_done")
        == "/accounts/password-change/done/"
    )


def test_password_reset_url():
    assert reverse("users:password_reset") == "/accounts/password-reset/"


def test_password_reset_done_url():
    assert (
        reverse("users:password_reset_done")
        == "/accounts/password-reset/done/"
    )


def test_password_reset_confirm_url():
    assert (
        reverse(
            "users:password_reset_confirm",
            kwargs={"uidb64": "abc", "token": "token-123"},
        )
        == "/accounts/password-reset/abc/token-123/"
    )


def test_password_reset_complete_url():
    assert (
        reverse("users:password_reset_complete")
        == "/accounts/password-reset/complete/"
    )
