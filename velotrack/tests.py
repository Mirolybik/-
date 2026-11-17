import base64
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Result, Ride, Route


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
        self.assertContains(response, f'href="/routes/{self.route_hilly.pk}/"')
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
        response = self.client.get(reverse("login"))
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
        logout = self.client.post(reverse("logout"))
        self.assertEqual(logout.status_code, 302)
        response = self.client.get(reverse("velotrack:index"))
        self.assertContains(response, "Вход")


class ManagementCommandTest(BaseDataTestCase):
    def test_export_and_import_json(self):
        import tempfile

        from django.core.management import call_command

        with tempfile.TemporaryDirectory() as tmpdir:
            call_command("export_json", data_dir=tmpdir, verbosity=0)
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
