from routes import (
    add_route,
    filter_routes_by_elevation,
    get_route_by_id,
    sort_routes_by_distance,
)


def test_add_and_get_route():
    routes = []
    created = add_route(routes, "Тестовый", 15.5, 100, "Гравий")
    assert len(routes) == 1
    assert created["id"] == 1

    fetched = get_route_by_id(routes, 1)
    assert fetched is not None
    assert fetched["title"] == "Тестовый"


def test_filter_routes_by_elevation():
    routes = [
        {"id": 1, "title": "Плоский", "elevation_gain_m": 20},
        {"id": 2, "title": "Холмистый", "elevation_gain_m": 250},
    ]
    filtered = list(filter_routes_by_elevation(routes, 100))
    assert len(filtered) == 1
    assert filtered[0]["id"] == 2


def test_sort_routes_by_distance():
    routes = [
        {"id": 1, "distance_km": 40.0},
        {"id": 2, "distance_km": 12.0},
    ]
    sorted_asc = sort_routes_by_distance(routes, reverse=False)
    assert sorted_asc[0]["id"] == 2
