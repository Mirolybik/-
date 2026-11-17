"""Простое ограничение частоты запросов к API.

Счётчик хранится в настроенном Django-кэше. Для одного процесса Gunicorn
подходит LocMemCache; при нескольких воркерах/серверах нужно подключить
общий кэш (например, Redis), не меняя код проверки.
"""

from django.conf import settings
from django.core.cache import cache

from .http import APIResponse


class RateLimiter:
    """Счётчик запросов в скользящем временном окне."""

    def __init__(self, request):
        self.request = request
        self.limit = int(getattr(settings, "API_THROTTLE_REQUESTS", 120))
        self.window = int(getattr(settings, "API_THROTTLE_WINDOW", 60))

    def client_key(self) -> str:
        if self.request.user.is_authenticated:
            return f"user:{self.request.user.pk}"
        # X-Real-IP выставляет только доверенный Nginx; иначе REMOTE_ADDR.
        ip = self.request.META.get("HTTP_X_REAL_IP") or self.request.META.get(
            "REMOTE_ADDR", "unknown"
        )
        return f"ip:{ip}"

    def check(self):
        """Возвращает ответ 429 или None, если лимит не превышен."""
        if self.limit <= 0:
            return None
        key = f"velotrack:api-throttle:{self.client_key()}"

        if cache.add(key, 1, timeout=self.window):
            count = 1
        else:
            try:
                count = cache.incr(key)
            except ValueError:
                cache.set(key, 1, timeout=self.window)
                count = 1

        if count > self.limit:
            return APIResponse.error(
                "rate_limited",
                "Слишком много запросов. Попробуйте позже.",
                status=429,
                headers={
                    "Retry-After": str(self.window),
                    "X-RateLimit-Limit": str(self.limit),
                    "X-RateLimit-Remaining": "0",
                },
            )
        return None
