"""Тесты представлений VeloTrack и разграничения доступа."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse
from django.utils import timezone

from velotrack.models import Ride, RideStatus

User = get_user_model()


def test_index_opens(client, db):
    """Проверяет успешное открытие главной страницы."""
    response = client.get(reverse("velotrack:index"))

    assert response.status_code == 200
    assert "velotrack/index.html" in [
        template.name for template in response.templates
    ]


def test_index_contains_status_statistics(
    client, ride, cancelled_ride, completed_ride
):
    """Проверяет статистику по статусам на главной странице."""
    response = client.get(reverse("velotrack:index"))

    counts = {
        item["value"]: item["count"]
        for item in response.context["status_groups"]
    }
    assert counts[RideStatus.ACTIVE] == 1
    assert counts[RideStatus.CANCELLED] == 1
    assert counts[RideStatus.COMPLETED] == 1


def test_routes_list_opens(client, route):
    """Проверяет открытие списка маршрутов."""
    response = client.get(reverse("velotrack:routes"))

    assert response.status_code == 200
    assert route in response.context["routes"]


def test_route_detail_opens(client, ride):
    """Проверяет карточку маршрута и связанную поездку."""
    response = client.get(
        reverse(
            "velotrack:route_detail",
            kwargs={"slug": ride.route.slug},
        )
    )

    assert response.status_code == 200
    assert response.context["route"] == ride.route
    assert ride in [row["ride"] for row in response.context["route_rides"]]


def test_route_detail_missing_returns_404(client, db):
    """Проверяет ответ 404 для несуществующего маршрута."""
    response = client.get(
        reverse("velotrack:route_detail", kwargs={"slug": "no-such-route"})
    )
    assert response.status_code == 404


def test_public_rides_list_opens(client, ride):
    """Проверяет публичный список поездок."""
    response = client.get(reverse("velotrack:rides"))

    assert response.status_code == 200
    assert ride in [row["ride"] for row in response.context["ride_rows"]]


def test_my_rides_opens(authenticated_client):
    """Проверяет открытие личного списка поездок."""
    response = authenticated_client.get(reverse("velotrack:my_rides"))

    assert response.status_code == 200


def test_my_rides_contains_only_own_rides(
    authenticated_client, ride, another_users_ride
):
    """Пользователь видит только собственные поездки."""
    response = authenticated_client.get(reverse("velotrack:my_rides"))

    ride_ids = [
        row["ride"].pk for row in response.context["ride_rows"]
    ]
    assert ride.pk in ride_ids
    assert another_users_ride.pk not in ride_ids
    assert len(ride_ids) == 1


def test_ride_detail_opens_for_owner(authenticated_client, ride):
    """Владелец открывает карточку своей поездки."""
    response = authenticated_client.get(
        reverse("velotrack:ride_detail", args=[ride.pk])
    )

    assert response.status_code == 200
    assert response.context["ride"] == ride


def test_ride_detail_missing_returns_404(authenticated_client, db):
    """Несуществующая поездка возвращает 404."""
    response = authenticated_client.get(
        reverse("velotrack:ride_detail", args=[999999])
    )
    assert response.status_code == 404


def test_ride_detail_foreign_returns_404(
    authenticated_client, another_users_ride
):
    """Чужая поездка недоступна даже по прямому адресу."""
    response = authenticated_client.get(
        reverse(
            "velotrack:ride_detail", args=[another_users_ride.pk]
        )
    )
    assert response.status_code == 404


def test_ride_update_opens_for_owner(authenticated_client, ride):
    """Владелец открывает форму редактирования своей поездки."""
    response = authenticated_client.get(
        reverse("velotrack:ride_update", args=[ride.pk])
    )
    assert response.status_code == 200


def test_ride_update_foreign_returns_404(
    authenticated_client, another_users_ride
):
    """Форма редактирования чужой поездки недоступна."""
    response = authenticated_client.get(
        reverse(
            "velotrack:ride_update", args=[another_users_ride.pk]
        )
    )
    assert response.status_code == 404


def test_ride_create_assigns_current_user(
    authenticated_client, user, another_user, route
):
    """Владелец назначается на сервере, а не из POST-данных."""
    day = timezone.localdate() + timedelta(days=4)
    response = authenticated_client.post(
        reverse("velotrack:ride_create"),
        {
            "route": route.pk,
            "rider": "Новая поездка",
            "date": day.isoformat(),
            "duration_min": 35,
            "created_by": another_user.pk,
        },
    )

    assert response.status_code == 302
    created = Ride.objects.get(rider="Новая поездка")
    assert created.created_by == user


def test_ride_create_rejects_duplicate_active_ride(
    authenticated_client, ride
):
    """Повторная активная поездка на маршрут и дату отклоняется."""
    response = authenticated_client.post(
        reverse("velotrack:ride_create"),
        {
            "route": ride.route.pk,
            "rider": "Дубль",
            "date": ride.date.isoformat(),
            "duration_min": 30,
        },
    )

    assert response.status_code == 200
    assert "уже есть активная поездка" in response.content.decode()
    assert not Ride.objects.filter(rider="Дубль").exists()


def test_ride_update_saves_changes_and_owner(
    authenticated_client, user, ride
):
    """Редактирование меняет запись, не создавая новую и не меняя владельца."""
    count_before = Ride.objects.count()
    response = authenticated_client.post(
        reverse("velotrack:ride_update", args=[ride.pk]),
        {
            "route": ride.route.pk,
            "rider": "Изменённый райдер",
            "date": ride.date.isoformat(),
            "duration_min": 70,
        },
    )

    assert response.status_code == 302
    ride.refresh_from_db()
    assert ride.rider == "Изменённый райдер"
    assert ride.duration_min == 70
    assert ride.created_by == user
    assert Ride.objects.count() == count_before


def test_cancel_requires_post(authenticated_client, ride):
    """GET-запрос не отменяет поездку."""
    response = authenticated_client.get(
        reverse("velotrack:ride_cancel", args=[ride.pk])
    )

    assert response.status_code == 405
    ride.refresh_from_db()
    assert ride.status == RideStatus.ACTIVE


def test_owner_can_cancel_own_ride(authenticated_client, ride):
    """POST-запрос владельца отменяет поездку."""
    response = authenticated_client.post(
        reverse("velotrack:ride_cancel", args=[ride.pk])
    )

    assert response.status_code == 302
    ride.refresh_from_db()
    assert ride.status == RideStatus.CANCELLED


def test_cancel_already_cancelled_returns_404(
    authenticated_client, cancelled_ride
):
    """Повторная отмена не меняет данные и возвращает 404."""
    response = authenticated_client.post(
        reverse("velotrack:ride_cancel", args=[cancelled_ride.pk])
    )

    assert response.status_code == 404
    cancelled_ride.refresh_from_db()
    assert cancelled_ride.status == RideStatus.CANCELLED


def test_cancel_completed_returns_404(
    authenticated_client, completed_ride
):
    """Завершённую поездку отменить нельзя."""
    response = authenticated_client.post(
        reverse("velotrack:ride_cancel", args=[completed_ride.pk])
    )

    assert response.status_code == 404
    completed_ride.refresh_from_db()
    assert completed_ride.status == RideStatus.COMPLETED


def test_foreign_cancel_returns_404_and_keeps_status(
    authenticated_client, another_users_ride
):
    """Чужую поездку нельзя отменить, её статус не меняется."""
    response = authenticated_client.post(
        reverse(
            "velotrack:ride_cancel", args=[another_users_ride.pk]
        )
    )

    assert response.status_code == 404
    another_users_ride.refresh_from_db()
    assert another_users_ride.status == RideStatus.ACTIVE


@pytest.mark.parametrize(
    "url_name",
    ["my_rides", "ride_create"],
)
def test_anonymous_redirected_from_protected_pages(
    client, db, url_name
):
    """Неавторизованный посетитель перенаправляется на вход."""
    response = client.get(reverse(f"velotrack:{url_name}"))

    assert response.status_code == 302
    assert reverse("users:login") in response["Location"]


@pytest.mark.parametrize(
    "url_name",
    ["ride_detail", "ride_update", "ride_cancel"],
)
def test_anonymous_redirected_from_ride_pages(
    client, ride, url_name
):
    """Защищённые страницы поездки требуют авторизации."""
    response = client.get(reverse(f"velotrack:{url_name}", args=[ride.pk]))

    assert response.status_code == 302
    assert reverse("users:login") in response["Location"]


def test_manager_can_open_foreign_ride(client, db, another_users_ride):
    """Менеджер с правом change_ride видит чужую поездку."""
    manager = User.objects.create_user(
        username="manager",
        password="manager_password123",
        name="Менеджер",
    )
    manager.groups.add(Group.objects.get(name="Менеджеры поездок"))
    client.force_login(manager)

    response = client.get(
        reverse(
            "velotrack:ride_detail", args=[another_users_ride.pk]
        )
    )
    assert response.status_code == 200
