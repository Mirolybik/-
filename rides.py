from typing import Any


def add_ride(
    rides: list[dict[str, Any]],
    route_id: int,
    ride_date: str,
    duration_min: int,
    rider: str
) -> dict[str, Any]:
    new_id = 1 if not rides else max(r["id"] for r in rides) + 1
    ride = {
        "id": new_id,
        "route_id": route_id,
        "date": ride_date,
        "duration_min": duration_min,
        "rider": rider
    }
    rides.append(ride)
    return ride


def get_ride_by_id(
    rides: list[dict[str, Any]], ride_id: int
) -> dict[str, Any] | None:
    for ride in rides:
        if ride.get("id") == ride_id:
            return ride
    return None


def cancel_ride(rides: list[dict[str, Any]], ride_id: int) -> bool:
    for index, ride in enumerate(rides):
        if ride.get("id") == ride_id:
            rides.pop(index)
            return True
    return False


def filter_rides_by_rider(
    rides: list[dict[str, Any]], rider_query: str
) -> list[dict[str, Any]]:
    query_lower = rider_query.lower()
    return [
        r for r in rides
        if query_lower in r.get("rider", "").lower()
    ]
