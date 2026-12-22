"""Тесты моделей VeloTrack: Route, Ride и Result."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from velotrack.models import Result, Ride, RideStatus, Route


def test_route_creation(route):
    """Проверяет создание маршрута и автоматический slug."""
    assert route.pk is not None
    assert route.title == "Тестовый маршрут"
    assert route.distance_km == Decimal("15.50")
    assert route.elevation_gain_m == 120
    assert route.surface == Route.Surface.ASPHALT
    assert route.slug


def test_route_str(route):
    """Проверяет строковое представление маршрута."""
    assert str(route) == f"{route.title} ({route.distance_km} км)"


def test_route_generated_is_long(db):
    """Проверяет вычисляемое поле is_long для короткого и длинного маршрута."""
    short = Route.objects.create(
        title="Короткий",
        distance_km=Decimal("10.00"),
    )
    long = Route.objects.create(
        title="Длинный",
        distance_km=Decimal("25.00"),
    )

    assert short.is_long is False
    assert long.is_long is True


def test_route_slug_is_unique(db):
    """Проверяет, что одинаковые названия получают разные slug."""
    first = Route.objects.create(
        title="Одинаковый маршрут",
        distance_km=Decimal("10.00"),
    )
    second = Route.objects.create(
        title="Одинаковый маршрут",
        distance_km=Decimal("12.00"),
    )

    assert first.slug != second.slug


def test_ride_creation(ride, user):
    """Проверяет создание активной поездки."""
    assert ride.pk is not None
    assert ride.status == RideStatus.ACTIVE
    assert ride.created_by == user
    assert ride.date >= timezone.localdate()


def test_ride_relations(ride, user, route):
    """Проверяет связи поездки с пользователем и маршрутом."""
    assert ride.created_by == user
    assert ride.route == route
    assert ride in route.rides.all()
    assert ride in user.velotrack_rides.all()


def test_ride_str(ride):
    """Проверяет строковое представление поездки."""
    expected = f"Поездка #{ride.pk} — {ride.rider} ({ride.date})"
    assert str(ride) == expected


def test_ride_default_status(db, user, route):
    """Проверяет статус active по умолчанию."""
    ride = Ride.objects.create(
        route=route,
        rider="Райдер",
        date=timezone.localdate() + timedelta(days=3),
        duration_min=45,
        created_by=user,
    )
    assert ride.status == RideStatus.ACTIVE


def test_result_relation(ride):
    """Проверяет связь результата с поездкой один-к-одному."""
    result = Result.objects.create(
        ride=ride,
        avg_speed_kmh=Decimal("18.50"),
        avg_hr=150,
        max_hr=180,
        hr_zone="Темповая (Зона 3: 70-80%)",
        calories=450,
    )

    ride.refresh_from_db()
    assert ride.result == result
    assert result.ride == ride
    assert str(result) == (
        f"Результат поездки #{ride.pk}: 18.50 км/ч"
    )


def test_ride_cancel_changes_status(ride):
    """Проверяет отмену поездки без удаления записи."""
    ride.cancel()
    ride.refresh_from_db()

    assert ride.status == RideStatus.CANCELLED
    assert Ride.objects.filter(pk=ride.pk).exists()


def test_repeated_cancel_keeps_status(ride):
    """Повторная отмена не меняет уже отменённую поездку."""
    ride.cancel()
    ride.cancel()
    ride.refresh_from_db()

    assert ride.status == RideStatus.CANCELLED


@pytest.mark.parametrize(
    "status",
    [RideStatus.ACTIVE, RideStatus.CANCELLED, RideStatus.COMPLETED],
)
def test_ride_status_choices(status):
    """Все статусы входят в допустимый набор RideStatus."""
    assert status in RideStatus.values
