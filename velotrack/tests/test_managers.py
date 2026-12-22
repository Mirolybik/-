"""Тесты QuerySet-менеджеров VeloTrack."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from velotrack.models import Ride, RideStatus, Route


def test_active_manager_returns_active_rides(ride):
    """Проверяет получение активных поездок."""
    assert ride in Ride.objects.active()


def test_active_manager_excludes_cancelled_rides(cancelled_ride):
    """Проверяет исключение отменённых поездок."""
    assert cancelled_ride not in Ride.objects.active()


def test_active_manager_excludes_completed_rides(completed_ride):
    """Проверяет исключение завершённых поездок."""
    assert completed_ride not in Ride.objects.active()


def test_cancelled_manager_returns_cancelled_rides(cancelled_ride):
    """Проверяет получение отменённых поездок."""
    assert cancelled_ride in Ride.objects.cancelled()


def test_completed_manager_returns_completed_rides(completed_ride):
    """Проверяет получение завершённых поездок."""
    assert completed_ride in Ride.objects.completed()


def test_for_date_returns_rides_for_selected_date(ride):
    """Проверяет фильтрацию поездок по дате."""
    assert ride in Ride.objects.for_date(ride.date)


def test_for_date_excludes_rides_for_other_dates(ride):
    """Проверяет исключение поездок с другой датой."""
    another_date = ride.date + timedelta(days=1)
    assert ride not in Ride.objects.for_date(another_date)


def test_active_ride_occupies_route_on_selected_date(ride):
    """Активная поездка находится по маршруту и дате."""
    occupied = (
        Ride.objects.active()
        .for_date(ride.date)
        .filter(route=ride.route)
    )
    assert occupied.exists()


def test_cancelled_ride_does_not_occupy_route(cancelled_ride):
    """Отменённая поездка не блокирует маршрут."""
    occupied = (
        Ride.objects.active()
        .for_date(cancelled_ride.date)
        .filter(route=cancelled_ride.route)
    )
    assert not occupied.exists()


def test_completed_ride_does_not_occupy_route(completed_ride):
    """Завершённая поездка не блокирует маршрут."""
    occupied = (
        Ride.objects.active()
        .for_date(completed_ride.date)
        .filter(route=completed_ride.route)
    )
    assert not occupied.exists()


def test_route_available_on_excludes_active_ride(ride):
    """Маршрут с активной поездкой недоступен на эту дату."""
    available = Route.objects.available_on(ride.date)
    assert ride.route not in available


def test_route_available_on_includes_cancelled_ride(cancelled_ride):
    """Маршрут доступен, если поездка отменена."""
    available = Route.objects.available_on(cancelled_ride.date)
    assert cancelled_ride.route in available


def test_route_available_on_includes_completed_ride(completed_ride):
    """Маршрут доступен, если поездка завершена."""
    available = Route.objects.available_on(completed_ride.date)
    assert completed_ride.route in available


@pytest.mark.parametrize(
    "status,manager_method",
    [
        (RideStatus.ACTIVE, "active"),
        (RideStatus.CANCELLED, "cancelled"),
        (RideStatus.COMPLETED, "completed"),
    ],
)
def test_status_manager_filters_only_selected_status(
    db, user, route, status, manager_method
):
    """Параметризованная проверка фильтрации по каждому статусу."""
    rides = {}
    for index, ride_status in enumerate(RideStatus.values):
        rides[ride_status] = Ride.objects.create(
            route=route,
            rider=f"Райдер {ride_status}",
            date=timezone.localdate() + timedelta(days=index + 1),
            duration_min=30,
            status=ride_status,
            created_by=user,
        )

    selected = getattr(Ride.objects, manager_method)()

    assert rides[status] in selected
    for ride_status, ride in rides.items():
        if ride_status != status:
            assert ride not in selected


def test_route_available_on_keeps_other_routes(ride):
    """Фильтр доступности не исключает маршруты без поездок."""
    other = Route.objects.create(
        title="Свободный маршрут",
        distance_km=Decimal("8.00"),
    )
    available = Route.objects.available_on(ride.date)
    assert other in available
