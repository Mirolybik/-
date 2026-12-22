import base64
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models import Avg, Count, Max, Q, Sum
from django.test import TestCase, override_settings
from django.urls import reverse

from ..models import Result, Ride, Route


def basic_auth(username: str, password: str) -> str:
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return f"Basic {token}"


class BaseDataTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        Result.objects.all().delete()
        Ride.objects.all().delete()
        Route.objects.all().delete()

        cls.route_hilly = Route.objects.create(
            title="Крылатские холмы",
            distance_km=Decimal("13.60"),
            elevation_gain_m=240,
            surface=Route.Surface.ASPHALT,
        )
        cls.route_flat = Route.objects.create(
            title="Набережные",
            distance_km=Decimal("32.00"),
            elevation_gain_m=45,
            surface=Route.Surface.GRAVEL,
        )
        cls.ride = Ride.objects.create(
            route=cls.route_hilly,
            rider="Иван М.",
            date=date(2026, 9, 15),
            duration_min=35,
        )
        cls.result = Result.objects.create(
            ride=cls.ride,
            avg_speed_kmh=Decimal("23.31"),
            avg_hr=165,
            max_hr=188,
            hr_zone="Анаэробная (Зона 4: 80-90%)",
            calories=420,
        )


class UrlNamesTest(TestCase):
    def test_named_urls_reverse(self):
        self.assertEqual(reverse("velotrack:index"), "/")
        self.assertEqual(reverse("velotrack:routes"), "/routes/")
        self.assertEqual(reverse("velotrack:route_detail", args=[5]), "/routes/5/")
        self.assertEqual(reverse("velotrack:rides"), "/rides/")
        self.assertEqual(reverse("velotrack:best"), "/best/")
        self.assertEqual(reverse("api:routes"), "/api/v1/routes/")
        self.assertEqual(reverse("api:best"), "/api/v1/best/")


class IndexViewTest(BaseDataTestCase):
    def test_index_shows_counts_and_record(self):
        response = self.client.get(reverse("velotrack:index"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "velotrack/base.html")
        self.assertTemplateUsed(response, "velotrack/index.html")
        self.assertContains(response, "Крылатские холмы")
        self.assertContains(response, "23.31")
        self.assertEqual(response.context["routes_count"], 2)
        self.assertEqual(response.context["rides_count"], 1)
        self.assertEqual(response.context["results_count"], 1)

    def test_index_renders_static_and_nav(self):
        response = self.client.get(reverse("velotrack:index"))
        self.assertContains(response, "/static/velotrack/css/style.css")
        self.assertContains(response, "/static/velotrack/js/main.js")
        self.assertContains(response, "/static/velotrack/img/logo.svg")


class RoutesViewTest(BaseDataTestCase):
    def test_routes_sorted_and_linked(self):
        response = self.client.get(reverse("velotrack:routes"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "velotrack/routes.html")
        self.assertEqual(
            [route.pk for route in response.context["routes"]],
            [self.route_hilly.pk, self.route_flat.pk],
        )
        self.assertContains(response, f'href="{self.route_hilly.get_absolute_url()}"')
        self.assertContains(response, "badge-asphalt")

    def test_route_detail_shows_ride(self):
        response = self.client.get(
            reverse("velotrack:route_detail", args=[self.route_hilly.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "velotrack/route_detail.html")
        self.assertContains(response, "Иван М.")
        self.assertContains(response, "15 сентября 2026 г.")
        self.assertEqual(len(response.context["route_rides"]), 1)

    def test_route_detail_without_rides(self):
        response = self.client.get(
            reverse("velotrack:route_detail", args=[self.route_flat.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ещё не зарегистрировано")

    def test_route_detail_404(self):
        response = self.client.get(
            reverse("velotrack:route_detail", args=[999])
        )
        self.assertEqual(response.status_code, 404)


class RidesViewTest(BaseDataTestCase):
    def test_rides_include_row(self):
        response = self.client.get(reverse("velotrack:rides"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "velotrack/_ride_row.html")
        self.assertContains(response, "Анаэробная")
        self.assertContains(response, "420")


class RoutesFiltersTest(BaseDataTestCase):
    def test_search_and_surface_filters(self):
        response = self.client.get(
            reverse("velotrack:routes"), {"search": "Набереж"}
        )
        self.assertEqual(len(response.context["routes"]), 1)
        self.assertEqual(response.context["routes"][0].pk, self.route_flat.pk)

        by_surface = self.client.get(
            reverse("velotrack:routes"), {"surface": Route.Surface.ASPHALT}
        )
        self.assertEqual(
            [route.pk for route in by_surface.context["routes"]],
            [self.route_hilly.pk],
        )

        invalid = self.client.get(
            reverse("velotrack:routes"), {"surface": "нет-такого"}
        )
        self.assertContains(invalid, "Неизвестный тип покрытия")

    def test_distance_range_filters(self):
        response = self.client.get(
            reverse("velotrack:routes"),
            {"min_distance": "20", "max_distance": "40"},
        )
        self.assertEqual(
            [route.pk for route in response.context["routes"]],
            [self.route_flat.pk],
        )

    def test_ordering_and_invalid_ordering(self):
        response = self.client.get(
            reverse("velotrack:routes"), {"ordering": "-distance_km"}
        )
        self.assertEqual(
            [route.pk for route in response.context["routes"]],
            [self.route_flat.pk, self.route_hilly.pk],
        )
        fallback = self.client.get(
            reverse("velotrack:routes"), {"ordering": "hacker"}
        )
        self.assertContains(fallback, "Неизвестное поле сортировки")
        self.assertEqual(
            fallback.context["routes"][0].pk, self.route_hilly.pk
        )

    def test_exclude_routes_without_rides(self):
        response = self.client.get(
            reverse("velotrack:routes"), {"without_rides": "1"}
        )
        self.assertEqual(
            [route.pk for route in response.context["routes"]],
            [self.route_flat.pk],
        )

    def test_annotate_rides_count(self):
        response = self.client.get(reverse("velotrack:routes"))
        counts = {
            route.pk: route.rides_count for route in response.context["routes"]
        }
        self.assertEqual(counts[self.route_hilly.pk], 1)
        self.assertEqual(counts[self.route_flat.pk], 0)

        hilly = next(
            route for route in response.context["routes"]
            if route.pk == self.route_hilly.pk
        )
        # F-выражение: 240 м на 13.6 км ≈ 17.65 м/км.
        self.assertAlmostEqual(float(hilly.climb_per_km), 17.65, places=2)

    def test_pagination_preserves_get_parameters(self):
        for index in range(7):
            Route.objects.create(
                title=f"Тестовый маршрут {index}",
                distance_km=Decimal("10.00"),
                elevation_gain_m=10,
                surface=Route.Surface.OTHER,
            )
        response = self.client.get(
            reverse("velotrack:routes"), {"search": "Тестовый", "page": 1}
        )
        self.assertEqual(len(response.context["routes"]), 5)
        self.assertEqual(response.context["page_obj"].paginator.count, 7)
        self.assertContains(response, "Страница 1 из 2")
        self.assertContains(response, "page=2")
        self.assertContains(response, "search=")

        second = self.client.get(
            reverse("velotrack:routes"), {"search": "Тестовый", "page": 2}
        )
        self.assertEqual(len(second.context["routes"]), 2)


class RidesFiltersTest(BaseDataTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.ride_without_result = Ride.objects.create(
            route=cls.route_flat,
            rider="Пётр С.",
            date=date(2026, 10, 1),
            duration_min=60,
        )
        Result.objects.create(
            ride=cls.ride_without_result,
            avg_speed_kmh=Decimal("15.00"),
            avg_hr=140,
            max_hr=170,
            hr_zone="Аэробная (Зона 2: 60-70%)",
            calories=500,
        )

    def test_rider_and_route_filters(self):
        by_rider = self.client.get(
            reverse("velotrack:rides"), {"rider": "Пётр"}
        )
        self.assertEqual(len(by_rider.context["ride_rows"]), 1)
        self.assertEqual(
            by_rider.context["ride_rows"][0]["ride"].pk,
            self.ride_without_result.pk,
        )

        by_route = self.client.get(
            reverse("velotrack:rides"), {"route": self.route_flat.pk}
        )
        self.assertEqual(len(by_route.context["ride_rows"]), 1)

        invalid = self.client.get(
            reverse("velotrack:rides"), {"route": "abc"}
        )
        self.assertContains(invalid, "целым положительным числом")

    def test_date_and_result_filters(self):
        response = self.client.get(
            reverse("velotrack:rides"),
            {"date_from": "2026-10-01", "date_to": "2026-10-31"},
        )
        self.assertEqual(
            [row["ride"].pk for row in response.context["ride_rows"]],
            [self.ride_without_result.pk],
        )

        no_result = Ride.objects.create(
            route=self.route_hilly,
            rider="Без результата",
            date=date(2026, 10, 5),
            duration_min=20,
        )
        hidden = self.client.get(
            reverse("velotrack:rides"), {"has_result": "yes"}
        )
        self.assertNotIn(
            no_result.pk,
            [row["ride"].pk for row in hidden.context["ride_rows"]],
        )
        shown = self.client.get(
            reverse("velotrack:rides"), {"has_result": "no"}
        )
        self.assertEqual(
            [row["ride"].pk for row in shown.context["ride_rows"]],
            [no_result.pk],
        )

    def test_related_field_min_speed_filter(self):
        response = self.client.get(
            reverse("velotrack:rides"), {"min_speed": "20"}
        )
        self.assertEqual(
            [row["ride"].pk for row in response.context["ride_rows"]],
            [self.ride.pk],
        )
        invalid = self.client.get(
            reverse("velotrack:rides"), {"min_speed": "быстро"}
        )
        self.assertContains(invalid, "неотрицательным числом")

    def test_rides_pagination(self):
        for index in range(10):
            Ride.objects.create(
                route=self.route_hilly,
                rider=f"Райдер {index}",
                date=date(2026, 11, 1),
                duration_min=30,
            )
        response = self.client.get(reverse("velotrack:rides"), {"page": 2})
        self.assertEqual(response.context["page_obj"].paginator.count, 12)
        self.assertEqual(len(response.context["ride_rows"]), 2)
        self.assertContains(response, "Страница 2 из 2")

        out_of_range = self.client.get(
            reverse("velotrack:rides"), {"page": 999}
        )
        self.assertEqual(out_of_range.status_code, 200)
        self.assertEqual(out_of_range.context["page_obj"].number, 2)

        not_a_number = self.client.get(
            reverse("velotrack:rides"), {"page": "abc"}
        )
        self.assertEqual(not_a_number.status_code, 200)
        self.assertEqual(not_a_number.context["page_obj"].number, 1)


class OrmOperationsTest(BaseDataTestCase):
    def test_values_returns_dicts(self):
        rows = list(
            Route.objects.filter(pk=self.route_hilly.pk).values(
                "title", "surface"
            )
        )
        self.assertEqual(
            rows,
            [{"title": "Крылатские холмы", "surface": "Асфальт"}],
        )

    def test_aggregate_counts(self):
        stats = Route.objects.aggregate(
            routes=Count("id"),
            rides=Count("rides", distinct=True),
        )
        self.assertEqual(stats["routes"], 2)
        self.assertEqual(stats["rides"], 1)

    def test_aggregate_best_speed(self):
        best = Result.objects.aggregate(
            best_speed=Max("avg_speed_kmh"),
            avg_speed=Avg("avg_speed_kmh"),
            total_calories=Sum("calories"),
        )
        self.assertEqual(best["best_speed"], Decimal("23.31"))
        self.assertEqual(best["avg_speed"], Decimal("23.31"))
        self.assertEqual(best["total_calories"], 420)

    def test_annotate_and_related_filter(self):
        routes = Route.objects.annotate(
            rides_count=Count("rides", distinct=True),
            avg_speed=Avg("rides__result__avg_speed_kmh"),
        ).order_by("id")
        self.assertEqual(routes[0].rides_count, 1)
        self.assertEqual(routes[0].avg_speed, Decimal("23.31"))
        self.assertEqual(routes[1].rides_count, 0)
        self.assertIsNone(routes[1].avg_speed)

        related = Route.objects.filter(rides__result__avg_speed_kmh__gte=20)
        self.assertEqual([route.pk for route in related], [self.route_hilly.pk])

    def test_exclude_and_q_search(self):
        without_rides = Route.objects.exclude(rides__isnull=False)
        self.assertEqual([route.pk for route in without_rides], [self.route_flat.pk])

        found = Route.objects.filter(
            Q(title__icontains="холмы") | Q(surface=Route.Surface.GRAVEL)
        ).order_by("id")
        self.assertEqual(
            [route.pk for route in found],
            [self.route_hilly.pk, self.route_flat.pk],
        )

    def test_dashboard_service_uses_aggregate(self):
        from ..services import DashboardService

        stats = DashboardService.stats()
        self.assertEqual(stats["routes_count"], 2)
        self.assertEqual(stats["rides_count"], 1)
        self.assertEqual(stats["results_count"], 1)


class SlugAndGeneratedFieldTest(BaseDataTestCase):
    def test_slug_generated_and_unique(self):
        self.assertEqual(self.route_hilly.slug, "krylatskie-holmy")
        self.assertEqual(self.route_flat.slug, "naberezhnye")

        duplicate = Route.objects.create(
            title="Крылатские холмы",
            distance_km=Decimal("5.00"),
        )
        self.assertEqual(duplicate.slug, "krylatskie-holmy-2")
        self.assertNotEqual(duplicate.slug, self.route_hilly.slug)

    def test_get_absolute_url_uses_slug_route(self):
        self.assertEqual(
            self.route_hilly.get_absolute_url(),
            f"/routes/{self.route_hilly.slug}/",
        )
        self.assertEqual(
            reverse(
                "velotrack:route_detail",
                kwargs={"slug": self.route_hilly.slug},
            ),
            self.route_hilly.get_absolute_url(),
        )
        response = self.client.get(self.route_hilly.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["route"].pk, self.route_hilly.pk)

    def test_legacy_id_url_and_unknown_slug(self):
        by_id = self.client.get(
            reverse("velotrack:route_detail_by_id", args=[self.route_hilly.pk])
        )
        self.assertEqual(by_id.status_code, 200)
        missing = self.client.get(
            reverse("velotrack:route_detail", kwargs={"slug": "no-such-route"})
        )
        self.assertEqual(missing.status_code, 404)

    def test_generated_field_recalculates_on_save(self):
        self.assertFalse(self.route_hilly.is_long)
        self.assertTrue(self.route_flat.is_long)

        self.route_hilly.distance_km = Decimal("25.00")
        self.route_hilly.save()
        self.route_hilly.refresh_from_db()
        self.assertTrue(self.route_hilly.is_long)


class RideQuerySetTest(BaseDataTestCase):
    def test_status_methods(self):
        self.assertEqual(list(Ride.objects.active()), [self.ride])
        self.assertEqual(Ride.objects.cancelled().count(), 0)
        self.assertEqual(Ride.objects.completed().count(), 0)

        self.ride.status = Ride.Status.CANCELLED
        self.ride.save(update_fields=["status"])
        self.assertEqual(Ride.objects.active().count(), 0)
        self.assertEqual(list(Ride.objects.cancelled()), [self.ride])
        self.assertEqual(Ride.objects.completed().count(), 0)

    def test_for_date_results_and_fast(self):
        self.assertEqual(
            Ride.objects.for_date(date(2026, 9, 15)).count(), 1
        )
        self.assertEqual(
            Ride.objects.for_date(date(2026, 9, 16)).count(), 0
        )
        self.assertEqual(Ride.objects.with_results().count(), 1)
        self.assertEqual(Ride.objects.without_results().count(), 0)
        self.assertEqual(Ride.objects.fast(Decimal("20")).count(), 1)
        self.assertEqual(Ride.objects.fast(Decimal("30")).count(), 0)

    def test_available_on_excludes_active_rides(self):
        day = date(2026, 9, 15)
        self.assertEqual(
            list(Route.objects.available_on(day)),
            [self.route_flat],
        )

        self.ride.status = Ride.Status.CANCELLED
        self.ride.save(update_fields=["status"])
        self.assertEqual(
            set(Route.objects.available_on(day)),
            {self.route_hilly, self.route_flat},
        )


class RouteAvailabilityViewTest(BaseDataTestCase):
    def test_available_on_filter_in_browser(self):
        response = self.client.get(
            reverse("velotrack:routes"), {"available_on": "2026-09-15"}
        )
        self.assertEqual(
            [route.pk for route in response.context["routes"]],
            [self.route_flat.pk],
        )

        invalid = self.client.get(
            reverse("velotrack:routes"), {"available_on": "15.09.2026"}
        )
        self.assertContains(invalid, "Дата должна быть в формате")
        self.assertEqual(
            len(invalid.context["routes"]), 2
        )


class RideStatusViewTest(BaseDataTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.cancelled = Ride.objects.create(
            route=cls.route_flat,
            rider="Отменённая",
            date=date(2026, 10, 10),
            duration_min=20,
            status=Ride.Status.CANCELLED,
        )
        cls.completed = Ride.objects.create(
            route=cls.route_flat,
            rider="Завершённая",
            date=date(2026, 10, 11),
            duration_min=45,
            status=Ride.Status.COMPLETED,
        )

    def test_status_filter_in_browser(self):
        expected = {
            Ride.Status.ACTIVE: {self.ride.pk},
            Ride.Status.CANCELLED: {self.cancelled.pk},
            Ride.Status.COMPLETED: {self.completed.pk},
        }
        for status, expected_ids in expected.items():
            response = self.client.get(
                reverse("velotrack:rides"), {"status": status}
            )
            self.assertEqual(
                {row["ride"].pk for row in response.context["ride_rows"]},
                expected_ids,
            )

    def test_unknown_status_shows_message(self):
        response = self.client.get(
            reverse("velotrack:rides"), {"status": "потеряна"}
        )
        self.assertContains(response, "Неизвестный статус поездки")
        self.assertEqual(
            len(response.context["ride_rows"]), 3
        )


class DashboardStatusStatsTest(BaseDataTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.ride.status = Ride.Status.CANCELLED
        cls.ride.save(update_fields=["status"])
        Ride.objects.create(
            route=cls.route_flat,
            rider="Завершённая",
            date=date(2026, 10, 12),
            duration_min=40,
            status=Ride.Status.COMPLETED,
        )

    def test_status_stats_aggregate(self):
        from ..services import DashboardService

        stats = DashboardService.status_stats()
        self.assertEqual(stats["active_count"], 0)
        self.assertEqual(stats["cancelled_count"], 1)
        self.assertEqual(stats["completed_count"], 1)

        groups = {
            item["value"]: item["count"]
            for item in DashboardService.status_groups()
        }
        self.assertEqual(groups["active"], 0)
        self.assertEqual(groups["cancelled"], 1)
        self.assertEqual(groups["completed"], 1)

    def test_index_renders_status_groups(self):
        response = self.client.get(reverse("velotrack:index"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["cancelled_count"], 1)
        self.assertContains(response, "Отменена")
        self.assertContains(response, "Завершена")


class ContextProcessorTest(BaseDataTestCase):
    def test_common_context_on_multiple_pages(self):
        for url in (
            reverse("velotrack:index"),
            reverse("velotrack:routes"),
            reverse("velotrack:rides"),
        ):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context["site_name"], "VeloTrack")
            self.assertEqual(response.context["routes_total"], 2)
            self.assertEqual(response.context["rides_total"], 1)
            self.assertContains(response, "Общие данные")


class AdminConfigurationTest(BaseDataTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin_user = get_user_model().objects.create_superuser(
            username="admin",
            password="secret123",
            email="admin@example.com",
        )

    def test_admin_options_and_inlines(self):
        from django.contrib import admin as django_admin

        from ..admin import RideAdmin, RideInline, RouteAdmin

        for model in (Route, Ride, Result):
            self.assertTrue(django_admin.site.is_registered(model))

        self.assertIn("status", RideAdmin.list_display)
        self.assertIn("status", RideAdmin.list_editable)
        self.assertIn("status", RideAdmin.list_filter)
        self.assertEqual(RideAdmin.list_per_page, 20)
        self.assertIn("mark_active", RideAdmin.actions)
        self.assertIn("mark_cancelled", RideAdmin.actions)
        self.assertIn("mark_completed", RideAdmin.actions)

        self.assertIn(RideInline, RouteAdmin.inlines)
        self.assertIn("slug", RouteAdmin.readonly_fields)
        self.assertIn("is_long", RouteAdmin.readonly_fields)
        self.assertIn("elevation_gain_m", RouteAdmin.list_editable)

    def test_admin_changelists_open(self):
        self.client.force_login(self.admin_user)
        for name in (
            "admin:velotrack_route_changelist",
            "admin:velotrack_ride_changelist",
            "admin:velotrack_result_changelist",
        ):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200, name)

    def test_admin_bulk_action_changes_status(self):
        self.client.force_login(self.admin_user)
        response = self.client.post(
            reverse("admin:velotrack_ride_changelist"),
            {
                "action": "mark_cancelled",
                "_selected_action": [self.ride.pk],
            },
        )
        self.assertEqual(response.status_code, 302)
        self.ride.refresh_from_db()
        self.assertEqual(self.ride.status, Ride.Status.CANCELLED)


class BestViewTest(BaseDataTestCase):
    def test_best_result(self):
        response = self.client.get(reverse("velotrack:best"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "velotrack/best_result.html")
        self.assertContains(response, "23.31")
        self.assertContains(response, "Иван М.")


class EmptyDataTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        Result.objects.all().delete()
        Ride.objects.all().delete()
        Route.objects.all().delete()

    def test_index_handles_empty_collections(self):
        response = self.client.get(reverse("velotrack:index"))
        self.assertContains(response, "Результатов пока нет")
        self.assertEqual(response.context["routes_count"], 0)

    def test_routes_empty_state(self):
        response = self.client.get(reverse("velotrack:routes"))
        self.assertContains(response, "Маршруты не найдены")

    def test_rides_empty_state(self):
        response = self.client.get(reverse("velotrack:rides"))
        self.assertContains(response, "Поездки отсутствуют")

    def test_best_empty_state(self):
        response = self.client.get(reverse("velotrack:best"))
        self.assertContains(response, "Результатов пока нет")

    def test_route_detail_404_when_no_data(self):
        response = self.client.get(
            reverse("velotrack:route_detail", args=[1])
        )
        self.assertEqual(response.status_code, 404)


class APITestCase(BaseDataTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = get_user_model().objects.create_user(
            username="api_user",
            password="secret123",
        )
        cls.other_user = get_user_model().objects.create_user(
            username="other_user",
            password="secret456",
        )
        cls.staff_user = get_user_model().objects.create_user(
            username="staff_user",
            password="secret789",
            is_staff=True,
        )
        cls.auth = basic_auth("api_user", "secret123")
        cls.other_auth = basic_auth("other_user", "secret456")
        cls.staff_auth = basic_auth("staff_user", "secret789")
        cls.ride.created_by = cls.user
        cls.ride.save(update_fields=["created_by"])

    def post_json(self, url, payload, auth=None):
        headers = {"HTTP_AUTHORIZATION": auth} if auth else {}
        return self.client.post(
            url,
            data=json.dumps(payload),
            content_type="application/json",
            **headers,
        )

    def patch_json(self, url, payload, auth=None):
        headers = {"HTTP_AUTHORIZATION": auth} if auth else {}
        return self.client.patch(
            url,
            data=json.dumps(payload),
            content_type="application/json",
            **headers,
        )

    def test_api_index_and_health(self):
        response = self.client.get(reverse("api:index"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["version"], "1.0.0")
        health = self.client.get(reverse("api:health"))
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["database"], "ok")

    def test_schema_and_docs(self):
        schema = self.client.get(reverse("api:schema"))
        self.assertEqual(schema.status_code, 200)
        self.assertEqual(schema.json()["openapi"], "3.0.3")
        docs = self.client.get(reverse("api:docs"))
        self.assertContains(docs, "REST API VeloTrack")

    def test_routes_list_and_filters(self):
        response = self.client.get(reverse("api:routes"))
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["count"], 2)
        self.assertEqual(payload["results"][0]["id"], self.route_hilly.pk)

        filtered = self.client.get(
            reverse("api:routes"), {"surface": "gravel"}
        ).json()
        self.assertEqual(filtered["count"], 1)
        self.assertEqual(filtered["results"][0]["id"], self.route_flat.pk)

    def test_routes_without_rides_filter(self):
        payload = self.client.get(
            reverse("api:routes"), {"without_rides": "1"}
        ).json()
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["results"][0]["id"], self.route_flat.pk)

    def test_rides_related_filters(self):
        by_surface = self.client.get(
            reverse("api:rides"), {"surface": "asphalt"}
        ).json()
        self.assertEqual(by_surface["count"], 1)
        self.assertEqual(by_surface["results"][0]["id"], self.ride.pk)

        by_speed = self.client.get(
            reverse("api:rides"), {"min_speed": "20"}
        ).json()
        self.assertEqual(by_speed["count"], 1)
        self.assertEqual(by_speed["results"][0]["id"], self.ride.pk)

        too_fast = self.client.get(
            reverse("api:rides"), {"min_speed": "100"}
        ).json()
        self.assertEqual(too_fast["count"], 0)

    def test_results_filter_by_route_id(self):
        payload = self.client.get(
            reverse("api:results"), {"route_id": self.route_hilly.pk}
        ).json()
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["results"][0]["id"], self.result.pk)

        empty = self.client.get(
            reverse("api:results"), {"route_id": self.route_flat.pk}
        ).json()
        self.assertEqual(empty["count"], 0)

    def test_routes_pagination(self):
        response = self.client.get(
            reverse("api:routes"), {"limit": 1, "offset": 1}
        )
        payload = response.json()
        self.assertEqual(payload["count"], 2)
        self.assertEqual(len(payload["results"]), 1)
        self.assertIsNotNone(payload["previous"])
        self.assertIsNone(payload["next"])

    def test_write_requires_basic_auth(self):
        response = self.post_json(reverse("api:routes"), {
            "title": "Без авторизации",
            "distance_km": 10,
        })
        self.assertEqual(response.status_code, 401)
        self.assertIn("WWW-Authenticate", response.headers)

    def test_create_route(self):
        response = self.post_json(reverse("api:routes"), {
            "title": "Новый маршрут",
            "distance_km": 18.5,
            "elevation_gain_m": 120,
            "surface": "gravel",
        }, self.auth)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["surface"], "Гравий")
        self.assertIn("Location", response.headers)

    def test_create_route_validation(self):
        response = self.post_json(reverse("api:routes"), {
            "title": "",
            "distance_km": -1,
        }, self.auth)
        self.assertEqual(response.status_code, 400)
        details = response.json()["error"]["details"]
        self.assertIn("title", details)
        self.assertIn("distance_km", details)

    def test_patch_route(self):
        response = self.patch_json(
            reverse("api:route_detail", args=[self.route_hilly.pk]),
            {"surface": "gravel", "elevation_gain_m": 300},
            self.auth,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["surface"], "Гравий")
        self.assertEqual(response.json()["elevation_gain_m"], 300)

    def test_patch_result(self):
        response = self.patch_json(
            reverse("api:result_detail", args=[self.result.pk]),
            {"avg_hr": 150},
            self.auth,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["avg_hr"], 150)
        self.assertEqual(response.json()["hr_zone"], "Темповая (Зона 3: 70-80%)")

    def test_create_ride_with_result(self):
        response = self.post_json(reverse("api:rides"), {
            "route_id": self.route_flat.pk,
            "rider": "Пётр",
            "date": "2026-10-01",
            "duration_min": 60,
            "avg_hr": 150,
            "max_hr": 180,
        }, self.auth)
        self.assertEqual(response.status_code, 201)
        payload = response.json()
        self.assertEqual(payload["result"]["avg_speed_kmh"], 32.0)
        self.assertEqual(payload["created_by"], "api_user")

    def test_patch_ride_recalculates_result(self):
        url = reverse("api:ride_detail", args=[self.ride.pk])
        response = self.patch_json(url, {"duration_min": 70}, self.auth)
        self.assertEqual(response.status_code, 200)
        # 13.6 км за 70 минут ≈ 11.66 км/ч
        self.assertEqual(response.json()["result"]["avg_speed_kmh"], 11.66)

    def test_create_result_and_conflict(self):
        ride = Ride.objects.create(
            route=self.route_flat,
            rider="Без результата",
            date=date(2026, 10, 2),
            duration_min=60,
            created_by=self.user,
        )
        response = self.post_json(reverse("api:results"), {
            "ride_id": ride.pk,
            "avg_hr": 140,
            "max_hr": 170,
        }, self.auth)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["calories"], 588)

        conflict = self.post_json(reverse("api:results"), {
            "ride_id": ride.pk,
            "avg_hr": 140,
            "max_hr": 170,
        }, self.auth)
        self.assertEqual(conflict.status_code, 409)

    def test_ride_permissions(self):
        url = reverse("api:ride_detail", args=[self.ride.pk])
        response = self.patch_json(url, {"rider": "Чужой"}, self.other_auth)
        self.assertEqual(response.status_code, 403)
        staff_response = self.patch_json(url, {"rider": "Staff"}, self.staff_auth)
        self.assertEqual(staff_response.status_code, 200)

    def test_delete_route_with_rides_conflict(self):
        response = self.client.delete(
            reverse("api:route_detail", args=[self.route_hilly.pk]),
            HTTP_AUTHORIZATION=self.staff_auth,
        )
        self.assertEqual(response.status_code, 409)

    def test_delete_empty_route(self):
        route = Route.objects.create(
            title="Пустой маршрут",
            distance_km=Decimal("5.00"),
            elevation_gain_m=10,
            surface=Route.Surface.GROUND,
        )
        response = self.client.delete(
            reverse("api:route_detail", args=[route.pk]),
            HTTP_AUTHORIZATION=self.staff_auth,
        )
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Route.objects.filter(pk=route.pk).exists())

    def test_head_request(self):
        response = self.client.head(reverse("api:routes"))
        self.assertEqual(response.status_code, 200)

    def test_best_empty(self):
        Result.objects.all().delete()
        response = self.client.get(reverse("api:best"))
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["best"])

    def test_delete_ride_cascades_result(self):
        ride = Ride.objects.create(
            route=self.route_flat,
            rider="На удаление",
            date=date(2026, 10, 3),
            duration_min=30,
            created_by=self.user,
        )
        Result.objects.create(
            ride=ride,
            avg_speed_kmh=Decimal("64.00"),
            avg_hr=150,
            max_hr=180,
            hr_zone="Анаэробная (Зона 4: 80-90%)",
            calories=300,
        )
        response = self.client.delete(
            reverse("api:ride_detail", args=[ride.pk]),
            HTTP_AUTHORIZATION=self.auth,
        )
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Result.objects.filter(ride_id=ride.pk).exists())

    def test_best_endpoint(self):
        response = self.client.get(reverse("api:best"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["best"]["avg_speed_kmh"], 23.31)
        self.assertEqual(response.json()["ride"]["rider"], "Иван М.")

    def test_invalid_json_and_method(self):
        bad = self.client.post(
            reverse("api:routes"),
            data="{bad json",
            content_type="application/json",
            HTTP_AUTHORIZATION=self.auth,
        )
        self.assertEqual(bad.status_code, 400)
        wrong_type = self.client.post(
            reverse("api:routes"),
            data="title=x",
            content_type="application/x-www-form-urlencoded",
            HTTP_AUTHORIZATION=self.auth,
        )
        self.assertEqual(wrong_type.status_code, 400)
        method = self.client.put(reverse("api:best"))
        self.assertEqual(method.status_code, 405)


class APIStatusAndSlugTest(BaseDataTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = get_user_model().objects.create_user(
            username="status_user",
            password="secret123",
        )
        cls.auth = basic_auth("status_user", "secret123")
        cls.ride.created_by = cls.user
        cls.ride.save(update_fields=["created_by"])

    def test_ride_representation_has_status(self):
        payload = self.client.get(
            reverse("api:ride_detail", args=[self.ride.pk])
        ).json()
        self.assertEqual(payload["status"], Ride.Status.ACTIVE)
        self.assertEqual(payload["status_label"], "Активна")

    def test_ride_status_filter_and_invalid_value(self):
        self.ride.status = Ride.Status.CANCELLED
        self.ride.save(update_fields=["status"])

        cancelled = self.client.get(
            reverse("api:rides"), {"status": "cancelled"}
        ).json()
        self.assertEqual(cancelled["count"], 1)
        self.assertEqual(cancelled["results"][0]["id"], self.ride.pk)

        active = self.client.get(
            reverse("api:rides"), {"status": "active"}
        ).json()
        self.assertEqual(active["count"], 0)

        invalid = self.client.get(
            reverse("api:rides"), {"status": "lost"}
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("status", invalid.json()["error"]["details"])

    def test_create_ride_with_status_and_patch(self):
        response = self.client.post(
            reverse("api:rides"),
            data=json.dumps({
                "route_id": self.route_flat.pk,
                "rider": "Статусный",
                "date": "2026-10-10",
                "duration_min": 40,
                "status": "completed",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=self.auth,
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "completed")

        ride_id = response.json()["id"]
        patched = self.client.patch(
            reverse("api:ride_detail", args=[ride_id]),
            data=json.dumps({"status": "cancelled"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=self.auth,
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.json()["status"], "cancelled")

    def test_route_representation_has_slug_and_generated_flag(self):
        payload = self.client.get(
            reverse("api:route_detail", args=[self.route_flat.pk])
        ).json()
        self.assertEqual(payload["slug"], self.route_flat.slug)
        self.assertTrue(payload["is_long"])
        self.assertEqual(payload["url"], self.route_flat.get_absolute_url())

    def test_routes_available_on_filter(self):
        payload = self.client.get(
            reverse("api:routes"), {"available_on": "2026-09-15"}
        ).json()
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["results"][0]["id"], self.route_flat.pk)

        invalid = self.client.get(
            reverse("api:routes"), {"available_on": "not-a-date"}
        )
        self.assertEqual(invalid.status_code, 400)


class APIThrottleTest(BaseDataTestCase):
    def setUp(self):
        cache.clear()

    @override_settings(API_THROTTLE_REQUESTS=2, API_THROTTLE_WINDOW=60)
    def test_rate_limit(self):
        url = reverse("api:routes")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error"]["code"], "rate_limited")
        self.assertIn("Retry-After", response.headers)


class JsonFilesStillValidTest(TestCase):
    def test_json_files_are_valid_lists(self):
        data_dir = Path(settings.BASE_DIR) / "cli" / "data"
        for name in ("routes", "rides", "results"):
            with (data_dir / f"{name}.json").open(encoding="utf-8") as handle:
                self.assertIsInstance(json.load(handle), list)


class AuthPageTest(BaseDataTestCase):
    def test_login_page_is_available(self):
        response = self.client.get(reverse("users:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Вход в VeloTrack")
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password"')

    def test_login_and_logout(self):
        get_user_model().objects.create_user(
            username="web_user", password="secret123"
        )
        self.assertTrue(
            self.client.login(username="web_user", password="secret123")
        )
        response = self.client.get(reverse("velotrack:index"))
        self.assertContains(response, "web_user")
        logout = self.client.post(reverse("users:logout"))
        self.assertEqual(logout.status_code, 302)
        response = self.client.get(reverse("velotrack:index"))
        self.assertContains(response, "Вход")


class ManagementCommandTest(BaseDataTestCase):
    def test_export_and_import_json(self):
        import tempfile

        from django.core.management import call_command

        self.ride.status = Ride.Status.CANCELLED
        self.ride.save(update_fields=["status"])

        with tempfile.TemporaryDirectory() as tmpdir:
            call_command("export_json", data_dir=tmpdir, verbosity=0)
            with open(
                Path(tmpdir) / "routes.json", encoding="utf-8"
            ) as handle:
                routes_payload = json.load(handle)
            self.assertEqual(len(routes_payload), 2)
            self.assertIsInstance(routes_payload[0]["distance_km"], float)
            self.assertEqual(routes_payload[0]["surface"], "Асфальт")
            with open(
                Path(tmpdir) / "rides.json", encoding="utf-8"
            ) as handle:
                rides_payload = json.load(handle)
            self.assertEqual(rides_payload[0]["date"], "2026-09-15")
            self.assertEqual(
                rides_payload[0]["route_title"], "Крылатские холмы"
            )
            self.assertEqual(
                rides_payload[0]["status"], Ride.Status.CANCELLED
            )
            Result.objects.all().delete()
            Ride.objects.all().delete()
            Route.objects.all().delete()
            self.assertFalse(Route.objects.exists())
            call_command(
                "import_json", data_dir=tmpdir, clear=True, verbosity=0
            )
            self.assertEqual(Route.objects.count(), 2)
            self.assertEqual(Ride.objects.count(), 1)
            self.assertEqual(Result.objects.count(), 1)
            imported_ride = Ride.objects.get(pk=self.ride.pk)
            self.assertEqual(imported_ride.status, Ride.Status.CANCELLED)
            self.assertTrue(
                Route.objects.exclude(slug="").count() == 2
            )


class UserModelTest(TestCase):
    def test_auth_user_model_is_custom(self):
        self.assertEqual(settings.AUTH_USER_MODEL, "users.User")

    def test_user_str_prefers_display_name(self):
        user = get_user_model().objects.create_user(
            username="rider", password="secret123", name="Райдер"
        )
        self.assertEqual(str(user), "Райдер")

        unnamed = get_user_model().objects.create_user(
            username="no_name", password="secret123"
        )
        self.assertEqual(str(unnamed), "no_name")


class RegistrationTest(TestCase):
    def test_register_page_is_available(self):
        response = self.client.get(reverse("users:register"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "registration/register.html")
        for field in ("username", "name", "email", "password1", "password2"):
            self.assertContains(response, f'name="{field}"')

    def test_register_creates_user_with_hashed_password(self):
        response = self.client.post(
            reverse("users:register"),
            {
                "username": "new_rider",
                "name": "Новый Райдер",
                "email": "new@example.com",
                "password1": "VerySecret123!",
                "password2": "VerySecret123!",
            },
        )
        self.assertRedirects(response, reverse("users:register_done"))
        user = get_user_model().objects.get(username="new_rider")
        self.assertEqual(user.name, "Новый Райдер")
        self.assertEqual(user.email, "new@example.com")
        self.assertTrue(user.check_password("VerySecret123!"))
        self.assertNotEqual(user.password, "VerySecret123!")

    def test_register_rejects_duplicate_username(self):
        get_user_model().objects.create_user(
            username="taken", password="secret123", email="taken@example.com"
        )
        response = self.client.post(
            reverse("users:register"),
            {
                "username": "taken",
                "name": "Второй",
                "email": "second@example.com",
                "password1": "VerySecret123!",
                "password2": "VerySecret123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(get_user_model().objects.filter(username="taken").count(), 1)

    def test_register_requires_email(self):
        response = self.client.post(
            reverse("users:register"),
            {
                "username": "no_mail",
                "name": "Без почты",
                "email": "",
                "password1": "VerySecret123!",
                "password2": "VerySecret123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            get_user_model().objects.filter(username="no_mail").exists()
        )


class ProfileTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="profile_user",
            password="secret123",
            name="Старое Имя",
            email="old@example.com",
        )

    def test_profile_requires_login(self):
        url = reverse("users:profile")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("users:login"), response["Location"])

    def test_profile_shows_and_updates_current_user(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("users:profile"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "profile_user")
        self.assertContains(response, "Старое Имя")

        response = self.client.post(
            reverse("users:profile"),
            {"name": "Новое Имя", "email": "new@example.com"},
        )
        self.assertRedirects(response, reverse("users:profile"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.name, "Новое Имя")
        self.assertEqual(self.user.email, "new@example.com")

    def test_profile_cannot_change_username(self):
        self.client.force_login(self.user)
        self.client.post(
            reverse("users:profile"),
            {
                "username": "hacked",
                "name": "Имя",
                "email": "mail@example.com",
            },
        )
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "profile_user")


class PasswordChangeTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="pass_user", password="oldSecret123!"
        )

    def test_password_change_requires_login(self):
        response = self.client.get(reverse("users:password_change"))
        self.assertEqual(response.status_code, 302)

    def test_password_change_updates_password(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("users:password_change"),
            {
                "old_password": "oldSecret123!",
                "new_password1": "newSecret456!",
                "new_password2": "newSecret456!",
            },
        )
        self.assertRedirects(response, reverse("users:password_change_done"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("newSecret456!"))


class PasswordResetTest(TestCase):
    def test_filebased_email_backend_is_configured(self):
        # Во время тестов Django подменяет MAILERS на locmem, поэтому
        # проверяем исходный модуль настроек проекта.
        from velotrack_project import settings as project_settings

        config = project_settings.MAILERS["default"]
        self.assertEqual(
            config["BACKEND"],
            "django.core.mail.backends.filebased.EmailBackend",
        )
        self.assertEqual(
            Path(config["OPTIONS"]["file_path"]),
            Path(project_settings.BASE_DIR) / "sent_emails",
        )

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="reset_user",
            password="secret123",
            email="reset@example.com",
        )

    def test_reset_page_is_available(self):
        response = self.client.get(reverse("users:password_reset"))
        self.assertEqual(response.status_code, 200)

    def test_reset_sends_email_with_confirm_link(self):
        from django.core import mail

        mail.outbox = []
        with override_settings(
            MAILERS={
                "default": {
                    "BACKEND": "django.core.mail.backends.locmem.EmailBackend",
                },
            },
        ):
            response = self.client.post(
                reverse("users:password_reset"),
                {"email": self.user.email},
            )
        self.assertRedirects(response, reverse("users:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertIn("Восстановление пароля", message.subject)
        self.assertIn(
            "http://testserver/accounts/password-reset/", message.body
        )
        self.assertIn("reset@example.com", message.to)


class RideAccessControlTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.route = Route.objects.create(
            title="Тестовый маршрут",
            distance_km=Decimal("10.00"),
            elevation_gain_m=10,
            surface=Route.Surface.ASPHALT,
        )
        User = get_user_model()
        cls.owner = User.objects.create_user(
            username="owner", password="secret123", name="Владелец"
        )
        cls.other = User.objects.create_user(
            username="other", password="secret123", name="Другой"
        )
        cls.manager = User.objects.create_user(
            username="manager", password="secret123", name="Менеджер"
        )
        from django.contrib.auth.models import Group

        cls.manager.groups.add(Group.objects.get(name="Менеджеры поездок"))
        cls.ride = Ride.objects.create(
            route=cls.route,
            rider="Поездка владельца",
            date=date(2027, 11, 1),
            duration_min=40,
            created_by=cls.owner,
        )

    def test_anonymous_cannot_open_ride_pages(self):
        urls = [
            reverse("velotrack:my_rides"),
            reverse("velotrack:ride_detail", args=[self.ride.pk]),
            reverse("velotrack:ride_create"),
            reverse("velotrack:ride_update", args=[self.ride.pk]),
            reverse("velotrack:ride_cancel", args=[self.ride.pk]),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("users:login"), response["Location"])

    def test_owner_can_open_and_edit_own_ride(self):
        self.client.force_login(self.owner)
        self.assertEqual(
            self.client.get(reverse("velotrack:my_rides")).status_code, 200
        )
        self.assertEqual(
            self.client.get(
                reverse("velotrack:ride_detail", args=[self.ride.pk])
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(
                reverse("velotrack:ride_update", args=[self.ride.pk])
            ).status_code,
            200,
        )

    def test_owner_can_cancel_only_own_ride(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("velotrack:ride_cancel", args=[self.ride.pk])
        )
        self.assertRedirects(response, reverse("velotrack:my_rides"))
        self.ride.refresh_from_db()
        self.assertEqual(self.ride.status, Ride.Status.CANCELLED)

    def test_other_user_gets_404_for_foreign_ride(self):
        self.client.force_login(self.other)
        for url in (
            reverse("velotrack:ride_detail", args=[self.ride.pk]),
            reverse("velotrack:ride_update", args=[self.ride.pk]),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

        self.assertEqual(
            self.client.post(
                reverse("velotrack:ride_cancel", args=[self.ride.pk])
            ).status_code,
            404,
        )

        response = self.client.get(reverse("velotrack:my_rides"))
        self.assertNotContains(response, "Поездка владельца")

    def test_manager_with_group_can_manage_foreign_ride(self):
        self.client.force_login(self.manager)
        self.assertTrue(self.manager.has_perm("velotrack.change_ride"))
        self.assertTrue(self.manager.has_perm("velotrack.cancel_ride"))
        self.assertEqual(
            self.client.get(
                reverse("velotrack:ride_detail", args=[self.ride.pk])
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(
                reverse("velotrack:ride_update", args=[self.ride.pk])
            ).status_code,
            200,
        )
        response = self.client.post(
            reverse("velotrack:ride_cancel", args=[self.ride.pk])
        )
        self.assertRedirects(response, reverse("velotrack:my_rides"))
        self.ride.refresh_from_db()
        self.assertEqual(self.ride.status, Ride.Status.CANCELLED)

    def test_create_assigns_current_user_as_owner(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("velotrack:ride_create"),
            {
                "route": self.route.pk,
                "rider": "Новая поездка",
                "date": "2027-11-02",
                "duration_min": 30,
                "created_by": self.other.pk,
            },
        )
        self.assertRedirects(response, reverse("velotrack:my_rides"))
        ride = Ride.objects.get(rider="Новая поездка")
        self.assertEqual(ride.created_by, self.owner)

    def test_create_rejects_duplicate_active_ride(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("velotrack:ride_create"),
            {
                "route": self.route.pk,
                "rider": "Дубль",
                "date": self.ride.date.isoformat(),
                "duration_min": 30,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "уже есть активная поездка")
        self.assertFalse(Ride.objects.filter(rider="Дубль").exists())

    def test_cancel_requires_post(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse("velotrack:ride_cancel", args=[self.ride.pk])
        )
        self.assertEqual(response.status_code, 405)
        self.ride.refresh_from_db()
        self.assertEqual(self.ride.status, Ride.Status.ACTIVE)


class ManagerGroupMigrationTest(TestCase):
    def test_manager_group_has_ride_permissions(self):
        from django.contrib.auth.models import Group, Permission

        group = Group.objects.get(name="Менеджеры поездок")
        self.assertEqual(
            set(group.permissions.values_list("codename", flat=True)),
            {"view_ride", "change_ride", "cancel_ride"},
        )
        self.assertTrue(
            Permission.objects.filter(
                content_type__app_label="velotrack",
                codename="cancel_ride",
            ).exists()
        )


class CustomUserAdminTest(TestCase):
    def test_custom_user_is_registered_in_admin(self):
        from django.contrib import admin
        from users.models import User

        self.assertTrue(admin.site.is_registered(User))
