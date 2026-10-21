from django.http import Http404
from django.shortcuts import render

from results import get_best_speed_result, get_result_by_ride_id
from rides import get_ride_by_id
from routes import get_route_by_id, sort_routes_by_distance
from storage import load_data

ROUTES_FILE = "data/routes.json"
RIDES_FILE = "data/rides.json"
RESULTS_FILE = "data/results.json"


def _load_all() -> tuple[list, list, list]:
    """Загружает маршруты, поездки и результаты из JSON-файлов."""
    return (
        load_data(ROUTES_FILE),
        load_data(RIDES_FILE),
        load_data(RESULTS_FILE),
    )


def _decorate_rides(rides: list, routes: list, results: list) -> list[dict]:
    """Собирает поездку вместе с маршрутом и результатом для шаблона."""
    decorated = []
    for ride in rides:
        route = get_route_by_id(routes, ride["route_id"])
        result = get_result_by_ride_id(results, ride["id"])
        decorated.append({
            "ride": ride,
            "route": route,
            "result": result,
        })
    return decorated


def index(request):
    routes, rides, results = _load_all()
    best = get_best_speed_result(results)
    best_ride = get_ride_by_id(rides, best["ride_id"]) if best else None
    best_route = (
        get_route_by_id(routes, best_ride["route_id"]) if best_ride else None
    )
    return render(request, "velotrack/index.html", {
        "routes_count": len(routes),
        "rides_count": len(rides),
        "results_count": len(results),
        "best": best,
        "best_ride": best_ride,
        "best_route": best_route,
    })


def routes_list(request):
    routes, _, _ = _load_all()
    return render(request, "velotrack/routes.html", {
        "routes": sort_routes_by_distance(routes),
    })


def route_detail(request, route_id: int):
    routes, rides, results = _load_all()
    route = get_route_by_id(routes, route_id)
    if route is None:
        raise Http404(f"Маршрут с ID {route_id} не найден")
    ride_rows = _decorate_rides(rides, routes, results)
    route_rides = [row for row in ride_rows if row["ride"]["route_id"] == route_id]
    return render(request, "velotrack/route_detail.html", {
        "route": route,
        "route_rides": route_rides,
    })


def rides_list(request):
    routes, rides, results = _load_all()
    ride_rows = _decorate_rides(rides, routes, results)
    return render(request, "velotrack/rides.html", {
        "ride_rows": ride_rows,
    })


def best_result(request):
    routes, rides, results = _load_all()
    best = get_best_speed_result(results)
    best_ride = get_ride_by_id(rides, best["ride_id"]) if best else None
    best_route = (
        get_route_by_id(routes, best_ride["route_id"]) if best_ride else None
    )
    return render(request, "velotrack/best_result.html", {
        "best": best,
        "best_ride": best_ride,
        "best_route": best_route,
    })
