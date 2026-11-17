"""Экспорт данных из БД обратно в JSON для CLI-версии проекта.

Использование:
    python manage.py export_json
    python manage.py export_json --data-dir /path/to/data
"""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from velotrack.models import Result, Ride, Route


class Command(BaseCommand):
    help = "Выгружает маршруты, поездки и результаты из БД в JSON-файлы."

    def add_arguments(self, parser):
        parser.add_argument(
            "--data-dir",
            default=str(Path(settings.BASE_DIR) / "cli" / "data"),
            help="Каталог для JSON-файлов CLI.",
        )

    def handle(self, *args, **options):
        data_dir = Path(options["data_dir"])
        data_dir.mkdir(parents=True, exist_ok=True)

        routes = [
            {
                "id": route.pk,
                "title": route.title,
                "distance_km": float(route.distance_km),
                "elevation_gain_m": route.elevation_gain_m,
                "surface": route.surface,
            }
            for route in Route.objects.order_by("id")
        ]
        rides = [
            {
                "id": ride.pk,
                "route_id": ride.route_id,
                "date": ride.date.isoformat(),
                "duration_min": ride.duration_min,
                "rider": ride.rider,
            }
            for ride in Ride.objects.select_related("route").order_by("id")
        ]
        results = [
            {
                "id": result.pk,
                "ride_id": result.ride_id,
                "avg_speed_kmh": float(result.avg_speed_kmh),
                "avg_hr": result.avg_hr,
                "max_hr": result.max_hr,
                "hr_zone": result.hr_zone,
                "calories": result.calories,
            }
            for result in Result.objects.order_by("id")
        ]

        for name, payload in (
            ("routes.json", routes),
            ("rides.json", rides),
            ("results.json", results),
        ):
            path = data_dir / name
            with path.open("w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")

        self.stdout.write(self.style.SUCCESS(
            f"Экспортировано: маршрутов {len(routes)}, "
            f"поездок {len(rides)}, результатов {len(results)} "
            f"в {data_dir}."
        ))
