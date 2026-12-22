"""Общие фикстуры pytest для автоматизированного тестирования VeloTrack.

Фикстуры создают изолированные объекты в тестовой базе данных. Основная
база ``db.sqlite3`` при запуске тестов не изменяется.
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from velotrack.models import Result, Ride, RideStatus, Route

User = get_user_model()


@pytest.fixture
def user(db):
    """Создаёт основного тестового пользователя."""
    return User.objects.create_user(
        username="test_user",
        email="test_user@example.com",
        password="test_password123",
        name="Тестовый пользователь",
    )


@pytest.fixture
def another_user(db):
    """Создаёт второго пользователя для проверки разграничения доступа."""
    return User.objects.create_user(
        username="another_user",
        email="another_user@example.com",
        password="test_password123",
        name="Другой пользователь",
    )


@pytest.fixture
def route(db):
    """Создаёт тестовый маршрут в очищенном наборе тестовых данных."""
    Result.objects.all().delete()
    Ride.objects.all().delete()
    Route.objects.all().delete()
    return Route.objects.create(
        title="Тестовый маршрут",
        distance_km=Decimal("15.50"),
        elevation_gain_m=120,
        surface=Route.Surface.ASPHALT,
    )


@pytest.fixture
def ride(db, user, route):
    """Создаёт активную поездку пользователя на будущую дату."""
    return Ride.objects.create(
        route=route,
        rider=user.name,
        date=timezone.localdate() + timedelta(days=1),
        duration_min=60,
        status=RideStatus.ACTIVE,
        created_by=user,
    )


@pytest.fixture
def cancelled_ride(db, user, route):
    """Создаёт отменённую поездку пользователя."""
    return Ride.objects.create(
        route=route,
        rider=user.name,
        date=timezone.localdate() + timedelta(days=1),
        duration_min=60,
        status=RideStatus.CANCELLED,
        created_by=user,
    )


@pytest.fixture
def completed_ride(db, user, route):
    """Создаёт завершённую поездку пользователя."""
    return Ride.objects.create(
        route=route,
        rider=user.name,
        date=timezone.localdate() + timedelta(days=1),
        duration_min=60,
        status=RideStatus.COMPLETED,
        created_by=user,
    )


@pytest.fixture
def another_users_ride(db, another_user, route):
    """Создаёт активную поездку второго пользователя."""
    return Ride.objects.create(
        route=route,
        rider=another_user.name,
        date=timezone.localdate() + timedelta(days=2),
        duration_min=45,
        status=RideStatus.ACTIVE,
        created_by=another_user,
    )


@pytest.fixture
def authenticated_client(client, user):
    """Возвращает клиент, авторизованный от имени основного пользователя."""
    client.force_login(user)
    return client
