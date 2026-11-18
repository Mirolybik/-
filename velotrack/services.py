"""Бизнес-логика VeloTrack, общая для сайта и REST API."""

from decimal import Decimal

from django.db.models import Count

from .calculations import RideCalculator
from .models import Result, Ride, Route


class ResultService:
    """Расчёт и изменение результатов поездок."""

    @staticmethod
    def build_values(ride: Ride, avg_hr: int, max_hr: int) -> dict:
        """Рассчитывает показатели результата по поездке и пульсу."""
        distance = float(ride.route.distance_km)
        avg_speed = RideCalculator.average_speed(
            distance, ride.duration_min
        )
        zone = RideCalculator.heart_rate_zone(avg_hr, max_hr)
        calories = RideCalculator.calories(ride.duration_min, avg_hr)
        return {
            "avg_speed_kmh": Decimal(str(avg_speed)),
            "avg_hr": avg_hr,
            "max_hr": max_hr,
            "hr_zone": zone,
            "calories": calories,
        }

    @classmethod
    def create(cls, ride: Ride, avg_hr: int, max_hr: int) -> Result:
        """Создаёт результат для поездки."""
        return Result.objects.create(
            ride=ride,
            **cls.build_values(ride, avg_hr, max_hr),
        )

    @classmethod
    def recalculate(
        cls,
        result: Result,
        *,
        avg_hr: int | None = None,
        max_hr: int | None = None,
    ) -> Result:
        """Пересчитывает результат после изменения поездки или пульса."""
        if avg_hr is not None:
            result.avg_hr = avg_hr
        if max_hr is not None:
            result.max_hr = max_hr
        values = cls.build_values(result.ride, result.avg_hr, result.max_hr)
        for field, value in values.items():
            setattr(result, field, value)
        result.save(update_fields=[*values.keys(), "updated_at"])
        return result

    @staticmethod
    def best() -> Result | None:
        """Возвращает результат с максимальной средней скоростью."""
        return (
            Result.objects.select_related("ride__route")
            .order_by("-avg_speed_kmh", "id")
            .first()
        )


class RideService:
    """Подготовка поездок для шаблонов."""

    @staticmethod
    def decorate(rides) -> list[dict]:
        """Готовит поездки для шаблонов: поездка + маршрут + результат."""
        return [
            {
                "ride": ride,
                "route": ride.route,
                "result": getattr(ride, "result", None),
            }
            for ride in rides
        ]


class DashboardService:
    """Счётчики для главной страницы."""

    @staticmethod
    def stats() -> dict:
        """Сводные счётчики одним aggregate-запросом."""
        return Route.objects.aggregate(
            routes_count=Count("id", distinct=True),
            rides_count=Count("rides", distinct=True),
            results_count=Count("rides__result", distinct=True),
        )
