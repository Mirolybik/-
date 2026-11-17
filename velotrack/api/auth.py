"""Аутентификация REST API.

Для операций изменения используется HTTP Basic. Это осознанное решение:
API работает без сессионных cookie, поэтому CSRF-атака на изменения через
браузер пользователя невозможна. В production Basic должен применяться
только по HTTPS.

Чтение (GET/HEAD/OPTIONS) доступно без аутентификации.
"""

import base64
import binascii

from django.contrib.auth import authenticate


class BasicAuthenticator:
    """Разбирает заголовок Authorization и проверяет HTTP Basic."""

    SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

    def __init__(self, request):
        self.request = request

    def resolve(self):
        """Возвращает пару (пользователь, сообщение об ошибке)."""
        header = self.request.META.get("HTTP_AUTHORIZATION", "")
        if not header:
            return None, None

        scheme, separator, credentials = header.partition(" ")
        if not separator or scheme.lower() != "basic":
            return None, "Поддерживается только HTTP Basic аутентификация."

        try:
            decoded = base64.b64decode(
                credentials, validate=True
            ).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            return None, "Некорректный заголовок Authorization."

        username, separator, password = decoded.partition(":")
        if not separator:
            return None, "Некорректный формат учётных данных."

        user = authenticate(
            self.request, username=username, password=password
        )
        if user is None or not user.is_active:
            return None, "Неверное имя пользователя или пароль."
        return user, None
