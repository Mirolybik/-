"""Тесты маршрутов приложения velotrack."""

from django.urls import reverse


def test_index_url():
    """Главная страница доступна по корневому адресу."""
    assert reverse("velotrack:index") == "/"


def test_routes_list_url():
    """Список маршрутов имеет ожидаемый адрес."""
    assert reverse("velotrack:routes") == "/routes/"


def test_route_detail_by_id_url():
    """Маршрут открывается по числовому идентификатору."""
    assert reverse("velotrack:route_detail_by_id", args=[5]) == "/routes/5/"


def test_route_detail_by_slug_url():
    """Маршрут открывается по slug."""
    assert (
        reverse("velotrack:route_detail", kwargs={"slug": "test-route"})
        == "/routes/test-route/"
    )


def test_rides_list_url():
    """Публичный список поездок доступен по /rides/."""
    assert reverse("velotrack:rides") == "/rides/"


def test_my_rides_url():
    """Личный список поездок доступен по /my/rides/."""
    assert reverse("velotrack:my_rides") == "/my/rides/"


def test_ride_create_url():
    """Создание поездки доступно по /rides/create/."""
    assert reverse("velotrack:ride_create") == "/rides/create/"


def test_ride_detail_url():
    """Карточка поездки формируется по идентификатору."""
    assert reverse("velotrack:ride_detail", args=[7]) == "/rides/7/"


def test_ride_update_url():
    """Редактирование поездки формируется по идентификатору."""
    assert (
        reverse("velotrack:ride_update", args=[7]) == "/rides/7/edit/"
    )


def test_ride_cancel_url():
    """Отмена поездки формируется по идентификатору."""
    assert (
        reverse("velotrack:ride_cancel", args=[7]) == "/rides/7/cancel/"
    )


def test_best_url():
    """Страница рекорда доступна по /best/."""
    assert reverse("velotrack:best") == "/best/"
