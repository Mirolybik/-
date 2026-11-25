"""Экспорт данных из БД обратно в JSON для CLI-версии проекта.

Использование:
    python manage.py export_json
    python manage.py export_json --data-dir /path/to/data
"""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import F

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

        # values() возвращает словари вместо объектов модели: это дешевле
        # по памяти и сразу даёт готовую структуру для JSON. Decimal и date
        # приводим к типам, которые умеет сериализовать json.dump.
        routes = list(
            Route.objects.order_by("id").values(
                "id", "title", "distance_km", "elevation_gain_m", "surface"
            )
        )
        for route in routes:
            route["distance_km"] = float(route["distance_km"])

        rides = list(
            Ride.objects.annotate(route_title=F("route__title"))
            .order_by("id")
            .values(
                "id",
                "route_id",
                "route_title",
                "date",
                "duration_min",
                "rider",
                "status",
            )
        )
        for ride in rides:
            ride["date"] = ride["date"].isoformat()

        results = list(
            Result.objects.order_by("id").values(
                "id",
                "ride_id",
                "avg_speed_kmh",
                "avg_hr",
                "max_hr",
                "hr_zone",
                "calories",
            )
        )
        for result in results:
            result["avg_speed_kmh"] = float(result["avg_speed_kmh"])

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
