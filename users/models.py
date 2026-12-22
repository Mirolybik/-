"""Пользовательская модель VeloTrack.

Наследуется от ``AbstractUser``: логин, пароль, email, флаги staff/superuser
и механизмы аутентификации берутся из Django. Дополнительное поле ``name``
используется для отображения имени в интерфейсе.
"""

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Пользователь системы с именем для отображения."""

    name = models.CharField(
        "имя для отображения",
        max_length=150,
    )

    REQUIRED_FIELDS = ["email", "name"]

    class Meta:
        verbose_name = "пользователь"
        verbose_name_plural = "пользователи"

    def __str__(self) -> str:
        return self.name or self.username
