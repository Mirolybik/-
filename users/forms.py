"""Формы регистрации, входа и профиля пользователя."""

from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    UserCreationForm,
)

from .models import User


class LoginForm(AuthenticationForm):
    """Форма входа с русскими подписями и понятным сообщением об ошибке."""

    error_messages = {
        "invalid_login": "Неверное имя пользователя или пароль.",
        "inactive": "Эта учётная запись отключена.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Логин"
        self.fields["password"].label = "Пароль"


class CustomUserCreationForm(UserCreationForm):
    """Регистрация пользователя с именем и обязательным email."""

    username = forms.CharField(
        label="Логин",
        max_length=150,
    )
    name = forms.CharField(
        label="Имя для отображения",
        max_length=150,
    )
    email = forms.EmailField(
        required=True,
        max_length=254,
        label="Электронная почта",
    )

    class Meta:
        model = User
        fields = ("username", "name", "email")

    field_order = [
        "username",
        "name",
        "email",
        "password1",
        "password2",
    ]


class UserProfileForm(forms.ModelForm):
    """Редактирование профиля: логин изменить нельзя."""

    name = forms.CharField(
        label="Имя для отображения",
        max_length=150,
    )
    email = forms.EmailField(
        required=True,
        max_length=254,
        label="Электронная почта",
    )

    class Meta:
        model = User
        fields = ("name", "email")
        labels = {
            "name": "Имя для отображения",
            "email": "Электронная почта",
        }
