"""Тесты форм регистрации и профиля пользователя."""

from users.forms import CustomUserCreationForm, UserProfileForm


def registration_data(**overrides):
    """Готовит корректные данные регистрационной формы."""
    data = {
        "username": "new_user",
        "email": "new_user@example.com",
        "name": "Новый пользователь",
        "password1": "StrongPassword123!",
        "password2": "StrongPassword123!",
    }
    data.update(overrides)
    return data


def test_registration_form_valid_data(db):
    """Проверяет корректные данные регистрации."""
    form = CustomUserCreationForm(data=registration_data())

    assert form.is_valid()


def test_registration_form_rejects_different_passwords(db):
    """Проверяет несовпадение пароля и подтверждения."""
    form = CustomUserCreationForm(
        data=registration_data(password2="AnotherPassword123!")
    )

    assert not form.is_valid()
    assert form.errors


def test_registration_form_rejects_existing_username(user):
    """Запрещает повторную регистрацию с занятым username."""
    form = CustomUserCreationForm(
        data=registration_data(
            username=user.username,
            email="another@example.com",
        )
    )

    assert not form.is_valid()
    assert "username" in form.errors


def test_registration_form_requires_email(db):
    """Проверяет обязательность электронной почты."""
    form = CustomUserCreationForm(data=registration_data(email=""))

    assert not form.is_valid()
    assert "email" in form.errors


def test_registration_form_saves_hashed_password(db):
    """Сохранённый пароль не совпадает с открытым текстом."""
    form = CustomUserCreationForm(data=registration_data())
    assert form.is_valid()

    saved = form.save()

    assert saved.pk is not None
    assert saved.password != "StrongPassword123!"
    assert saved.check_password("StrongPassword123!")


def test_profile_form_excludes_username(user):
    """Форма профиля не позволяет менять username."""
    form = UserProfileForm(instance=user)

    assert "username" not in form.fields
    assert set(form.fields) == {"name", "email"}


def test_profile_form_updates_allowed_fields(user):
    """Форма профиля сохраняет имя и email."""
    form = UserProfileForm(
        data={"name": "Обновлённое имя", "email": "updated@example.com"},
        instance=user,
    )

    assert form.is_valid()
    saved = form.save()
    saved.refresh_from_db()

    assert saved.name == "Обновлённое имя"
    assert saved.email == "updated@example.com"
    assert saved.username == "test_user"
