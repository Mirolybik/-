"""Контекстный процессор VeloTrack.

Значения из этого словаря доступны во всех шаблонах без явной передачи
из каждого представления: название сайта, общие счётчики и список статусов.
"""

from django.db.models import Count

from .models import Ride, Route


def velotrack_context(request) -> dict:
    """Возвращает общие данные для шаблонов.

    Счётчики считаются одним aggregate-запросом. Контекстный процессор
    вызывается при рендеринге любого шаблона проекта, поэтому здесь важна
    предсказуемая и небольшая нагрузка на базу.
    """
    totals = Route.objects.aggregate(
        routes_total=Count("id", distinct=True),
        rides_total=Count("rides", distinct=True),
    )
    return {
        "site_name": "VeloTrack",
        "site_tagline": "мониторинг велопоездок",
        "routes_total": totals["routes_total"],
        "rides_total": totals["rides_total"],
        "status_choices": Ride.Status.choices,
    }
