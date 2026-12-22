"""Тесты формы поездки RideForm."""

from datetime import timedelta

from django.utils import timezone

from velotrack.forms import RideForm
from velotrack.models import Ride, RideStatus


def form_data(route, day, **overrides):
    """Готовит данные формы с обязательными полями."""
    data = {
        "route": route.pk,
        "rider": "Тестовый райдер",
        "date": day,
        "duration_min": 45,
    }
    data.update(overrides)
    return data


def test_ride_form_valid_data(route):
    """Проверяет корректные данные новой поездки."""
    day = timezone.localdate() + timedelta(days=1)
    form = RideForm(data=form_data(route, day))

    assert form.is_valid()
    assert form.cleaned_data["date"] == day
    assert form.cleaned_data["route"] == route


def test_ride_form_rejects_past_date(route):
    """Проверяет запрет поездки на прошедшую дату."""
    day = timezone.localdate() - timedelta(days=1)
    form = RideForm(data=form_data(route, day))

    assert not form.is_valid()
    assert form.errors
    assert "date" in form.errors


def test_ride_form_rejects_occupied_route(ride):
    """Проверяет запрет второй активной поездки на тот же маршрут и дату."""
    form = RideForm(
        data=form_data(ride.route, ride.date, rider="Вторая поездка")
    )

    assert not form.is_valid()
    assert form.errors
    assert "уже есть активная поездка" in str(form.non_field_errors())


def test_ride_form_accepts_cancelled_ride_route(cancelled_ride):
    """Отменённая поездка не блокирует маршрут."""
    form = RideForm(
        data=form_data(cancelled_ride.route, cancelled_ride.date)
    )

    assert form.is_valid()


def test_ride_form_accepts_completed_ride_route(completed_ride):
    """Завершённая поездка не блокирует маршрут."""
    form = RideForm(
        data=form_data(completed_ride.route, completed_ride.date)
    )

    assert form.is_valid()


def test_ride_form_accepts_current_ride_data(ride):
    """Редактирование своей поездки не конфликтует с самой собой."""
    form = RideForm(
        data=form_data(ride.route, ride.date, rider=ride.rider),
        instance=ride,
    )

    assert form.is_valid()


def test_ride_form_rejects_conflict_with_another_ride(ride):
    """При редактировании конфликт с чужой активной поездкой запрещён."""
    Ride.objects.create(
        route=ride.route,
        rider="Другая поездка",
        date=ride.date,
        duration_min=30,
        status=RideStatus.ACTIVE,
        created_by=ride.created_by,
    )

    form = RideForm(
        data=form_data(ride.route, ride.date, rider=ride.rider),
        instance=ride,
    )

    assert not form.is_valid()
    assert "уже есть активная поездка" in str(form.non_field_errors())


def test_ride_form_rejects_zero_duration(route):
    """Проверяет минимальную длительность поездки."""
    day = timezone.localdate() + timedelta(days=1)
    form = RideForm(data=form_data(route, day, duration_min=0))

    assert not form.is_valid()
    assert "duration_min" in form.errors
