"""Импорт существующих JSON-данных в Django ORM.

Миграция одноразовая: если в таблицах уже есть маршруты, она ничего не
делает. Это позволяет безопасно применять её к пустой и к заполненной базе.
"""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.db import migrations


def _read_json(name: str) -> list:
    path = Path(settings.BASE_DIR) / "cli" / "data" / name
    if not path.exists():
        # Обратная совместимость со старой раскладкой проекта.
        path = Path(settings.BASE_DIR) / "data" / name
    if not path.exists():
        return []
    try:
        with path.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return []
    return data if isinstance(data, list) else []


def _zone(avg_hr: int, max_hr: int) -> str:
    if max_hr <= 0:
        return "Некорректный пульс"
    percentage = (avg_hr / max_hr) * 100.0
    if percentage < 60.0:
        return "Восстановительная (Зона 1: < 60%)"
    if percentage < 70.0:
        return "Аэробная (Зона 2: 60-70%)"
    if percentage < 80.0:
        return "Темповая (Зона 3: 70-80%)"
    if percentage < 90.0:
        return "Анаэробная (Зона 4: 80-90%)"
    return "Максимальная (Зона 5: > 90%)"


def import_json(apps, schema_editor):
    Route = apps.get_model("velotrack", "Route")
    Ride = apps.get_model("velotrack", "Ride")
    Result = apps.get_model("velotrack", "Result")

    if Route.objects.exists():
        return

    routes = {}
    for item in _read_json("routes.json"):
        try:
            route = Route.objects.create(
                id=item["id"],
                title=str(item["title"])[:120],
                distance_km=Decimal(str(item["distance_km"])),
                elevation_gain_m=int(item.get("elevation_gain_m", 0)),
                surface=str(item.get("surface", "Асфальт")),
            )
        except (KeyError, TypeError, ValueError):
            continue
        routes[route.pk] = route

    rides = {}
    for item in _read_json("rides.json"):
        try:
            route = routes[int(item["route_id"])]
            ride = Ride.objects.create(
                id=item["id"],
                route=route,
                rider=str(item["rider"])[:80],
                date=date.fromisoformat(str(item["date"])),
                duration_min=int(item["duration_min"]),
            )
        except (KeyError, TypeError, ValueError):
            continue
        rides[ride.pk] = ride

    for item in _read_json("results.json"):
        try:
            ride = rides[int(item["ride_id"])]
            avg_hr = int(item["avg_hr"])
            max_hr = int(item["max_hr"])
            if avg_hr > max_hr:
                continue
            duration = ride.duration_min
            distance = float(ride.route.distance_km)
            calculated_speed = round(distance / (duration / 60.0), 2)
            avg_speed = Decimal(
                str(item.get("avg_speed_kmh", calculated_speed))
            )
            Result.objects.create(
                id=item["id"],
                ride=ride,
                avg_speed_kmh=avg_speed,
                avg_hr=avg_hr,
                max_hr=max_hr,
                hr_zone=str(item.get("hr_zone") or _zone(avg_hr, max_hr))[:80],
                calories=int(
                    item.get("calories", int(duration * avg_hr * 0.07))
                ),
            )
        except (KeyError, TypeError, ValueError):
            continue


def reverse_import(apps, schema_editor):
    apps.get_model("velotrack", "Result").objects.all().delete()
    apps.get_model("velotrack", "Ride").objects.all().delete()
    apps.get_model("velotrack", "Route").objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("velotrack", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(import_json, reverse_import),
    ]
