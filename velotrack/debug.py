"""Правила показа Django Debug Toolbar."""

from django.conf import settings


def show_toolbar(request) -> bool:
    """Показывает панель только в DEBUG и только локальным адресам.

    Во время тестов Django принудительно выставляет ``DEBUG=False``, поэтому
    панель не вмешивается в ответы и не создаёт лишних запросов.
    """
    if not settings.DEBUG:
        return False
    internal_ips = getattr(settings, "INTERNAL_IPS", ())
    return request.META.get("REMOTE_ADDR") in internal_ips
