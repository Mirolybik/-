"""Импорт JSON-файлов проекта в базу данных.

Использование:
    python manage.py import_json
    python manage.py import_json --if-empty
    python manage.py import_json --clear
"""

import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from velotrack.models import Result, Ride, Route


def _read_json(path: Path) -> list:
    if not path.exists():
        return []
    try:
        with path.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise CommandError(f"Не удалось прочитать {path}: {exc}") from exc
    if not isinstance(data, list):
        raise CommandError(f"Файл {path} должен содержать JSON-массив.")
    return data


def _calculate_zone(avg_hr: int, max_hr: int) -> str:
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


class Command(BaseCommand):
    help = "Импортирует cli/data/*.json в БД."

    def add_arguments(self, parser):
        parser.add_argument(
            "--if-empty",
            action="store_true",
            help="Выполнять импорт только если в БД нет маршрутов.",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Удалить текущие данные перед импортом.",
        )
        parser.add_argument(
            "--data-dir",
            default=str(Path(settings.BASE_DIR) / "cli" / "data"),
            help="Каталог с JSON-файлами CLI.",
        )

    def handle(self, *args, **options):
        if options["if_empty"] and Route.objects.exists():
            self.stdout.write("База уже содержит маршруты — импорт пропущен.")
            return

        data_dir = Path(options["data_dir"])
        routes_data = _read_json(data_dir / "routes.json")
        rides_data = _read_json(data_dir / "rides.json")
        results_data = _read_json(data_dir / "results.json")

        with transaction.atomic():
            if options["clear"]:
                Result.objects.all().delete()
                Ride.objects.all().delete()
                Route.objects.all().delete()

            route_map = {}
            for item in routes_data:
                try:
                    route, _ = Route.objects.update_or_create(
                        pk=item["id"],
                        defaults={
                            "title": str(item["title"])[:120],
                            "distance_km": Decimal(str(item["distance_km"])),
                            "elevation_gain_m": int(
                                item.get("elevation_gain_m", 0)
                            ),
                            "surface": str(item.get("surface", "Асфальт")),
                        },
                    )
                except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
                    self.stderr.write(
                        f"Маршрут пропущен ({item!r}): {exc}"
                    )
                    continue
                route_map[route.pk] = route

            ride_map = {}
            for item in rides_data:
                try:
                    route = route_map[int(item["route_id"])]
                    ride, _ = Ride.objects.update_or_create(
                        pk=item["id"],
                        defaults={
                            "route": route,
                            "rider": str(item["rider"])[:80],
                            "date": date.fromisoformat(str(item["date"])),
                            "duration_min": int(item["duration_min"]),
                            "status": (
                                item.get("status")
                                if item.get("status") in Ride.Status.values
                                else Ride.Status.ACTIVE
                            ),
                        },
                    )
                except (KeyError, TypeError, ValueError) as exc:
                    self.stderr.write(f"Поездка пропущена ({item!r}): {exc}")
                    continue
                ride_map[ride.pk] = ride

            imported_results = 0
            for item in results_data:
                try:
                    ride = ride_map[int(item["ride_id"])]
                    avg_hr = int(item["avg_hr"])
                    max_hr = int(item["max_hr"])
                    if avg_hr > max_hr:
                        raise ValueError(
                            "средний пульс больше максимального"
                        )
                    distance = float(ride.route.distance_km)
                    speed = round(distance / (ride.duration_min / 60.0), 2)
                    Result.objects.update_or_create(
                        pk=item["id"],
                        defaults={
                            "ride": ride,
                            "avg_speed_kmh": Decimal(
                                str(item.get("avg_speed_kmh", speed))
                            ),
                            "avg_hr": avg_hr,
                            "max_hr": max_hr,
                            "hr_zone": str(
                                item.get("hr_zone")
                                or _calculate_zone(avg_hr, max_hr)
                            )[:80],
                            "calories": int(
                                item.get(
                                    "calories",
                                    int(ride.duration_min * avg_hr * 0.07),
                                )
                            ),
                        },
                    )
                except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
                    self.stderr.write(f"Результат пропущен ({item!r}): {exc}")
                    continue
                imported_results += 1

        self.stdout.write(self.style.SUCCESS(
            f"Импорт завершён: маршрутов {len(route_map)}, "
            f"поездок {len(ride_map)}, результатов {imported_results}."
        ))
