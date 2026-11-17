from collections.abc import Generator
from typing import Any


def add_route(
    routes: list[dict[str, Any]],
    title: str,
    distance_km: float,
    elevation_gain_m: int,
    surface: str
) -> dict[str, Any]:
    new_id = 1 if not routes else max(r["id"] for r in routes) + 1
    route = {
        "id": new_id,
        "title": title,
        "distance_km": round(distance_km, 2),
        "elevation_gain_m": elevation_gain_m,
        "surface": surface
    }
    routes.append(route)
    return route


def get_route_by_id(
    routes: list[dict[str, Any]], route_id: int
) -> dict[str, Any] | None:
    for route in routes:
        if route.get("id") == route_id:
            return route
    return None


def filter_routes_by_elevation(
    routes: list[dict[str, Any]], min_elevation: int
) -> Generator[dict[str, Any], None, None]:
    for route in routes:
        if route.get("elevation_gain_m", 0) >= min_elevation:
            yield route


def sort_routes_by_distance(
    routes: list[dict[str, Any]], reverse: bool = False
) -> list[dict[str, Any]]:
    return sorted(
        routes,
        key=lambda r: r.get("distance_km", 0.0),
        reverse=reverse
    )
