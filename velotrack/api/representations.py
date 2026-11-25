"""Представление моделей в JSON API."""


def route_data(route) -> dict:
    return {
        "id": route.pk,
        "title": route.title,
        "slug": route.slug,
        "url": route.get_absolute_url(),
        "distance_km": float(route.distance_km),
        "elevation_gain_m": route.elevation_gain_m,
        "is_long": route.is_long,
        "surface": route.surface,
        "surface_slug": route.surface_slug,
        "created_at": route.created_at.isoformat(),
        "updated_at": route.updated_at.isoformat(),
    }


def route_short(route) -> dict:
    return {
        "id": route.pk,
        "title": route.title,
        "slug": route.slug,
        "distance_km": float(route.distance_km),
        "surface": route.surface,
    }


def result_data(result) -> dict:
    return {
        "id": result.pk,
        "ride_id": result.ride_id,
        "avg_speed_kmh": float(result.avg_speed_kmh),
        "avg_hr": result.avg_hr,
        "max_hr": result.max_hr,
        "hr_zone": result.hr_zone,
        "calories": result.calories,
        "created_at": result.created_at.isoformat(),
        "updated_at": result.updated_at.isoformat(),
    }


def ride_data(ride) -> dict:
    result = getattr(ride, "result", None)
    return {
        "id": ride.pk,
        "route_id": ride.route_id,
        "route": route_short(ride.route),
        "rider": ride.rider,
        "date": ride.date.isoformat(),
        "duration_min": ride.duration_min,
        "status": ride.status,
        "status_label": ride.get_status_display(),
        "created_by": ride.created_by.username if ride.created_by else None,
        "result": result_data(result) if result else None,
        "created_at": ride.created_at.isoformat(),
        "updated_at": ride.updated_at.isoformat(),
    }
