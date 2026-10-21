import json
from unittest import mock

from django.test import SimpleTestCase
from django.urls import reverse

from velotrack import views

ROUTES = [
    {
        "id": 1,
        "title": "Крылатские холмы",
        "distance_km": 13.6,
        "elevation_gain_m": 240,
        "surface": "Асфальт",
    },
    {
        "id": 2,
        "title": "Набережные",
        "distance_km": 32.0,
        "elevation_gain_m": 45,
        "surface": "Гравий",
    },
]

RIDES = [
    {
        "id": 1,
        "route_id": 1,
        "date": "2026-09-15",
        "duration_min": 35,
        "rider": "Иван М.",
    },
]

RESULTS = [
    {
        "id": 1,
        "ride_id": 1,
        "avg_speed_kmh": 23.31,
        "avg_hr": 165,
        "max_hr": 188,
        "hr_zone": "Анаэробная (Зона 4: 80-90%)",
        "calories": 420,
    },
]


def fake_load_data(filepath):
    if filepath.endswith("routes.json"):
        return [dict(route) for route in ROUTES]
    if filepath.endswith("rides.json"):
        return [dict(ride) for ride in RIDES]
    return [dict(result) for result in RESULTS]


class WithDataMixin:
    def setUp(self):
        patcher = mock.patch.object(views, "load_data", side_effect=fake_load_data)
        self.addCleanup(patcher.stop)
        patcher.start()


class EmptyDataMixin:
    def setUp(self):
        patcher = mock.patch.object(views, "load_data", return_value=[])
        self.addCleanup(patcher.stop)
        patcher.start()


class UrlNamesTest(SimpleTestCase):
    def test_named_urls_reverse(self):
        self.assertEqual(reverse("velotrack:index"), "/")
        self.assertEqual(reverse("velotrack:routes"), "/routes/")
        self.assertEqual(reverse("velotrack:route_detail", args=[5]), "/routes/5/")
        self.assertEqual(reverse("velotrack:rides"), "/rides/")
        self.assertEqual(reverse("velotrack:best"), "/best/")


class IndexViewTest(WithDataMixin, SimpleTestCase):
    def test_index_shows_counts_and_record(self):
        response = self.client.get(reverse("velotrack:index"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "velotrack/base.html")
        self.assertTemplateUsed(response, "velotrack/index.html")
        self.assertContains(response, "Крылатские холмы")
        self.assertContains(response, "23.31")
        self.assertEqual(response.context["routes_count"], 2)
        self.assertEqual(response.context["rides_count"], 1)

    def test_index_renders_static_and_nav(self):
        response = self.client.get(reverse("velotrack:index"))
        self.assertContains(response, "/static/velotrack/css/style.css")
        self.assertContains(response, "/static/velotrack/js/main.js")
        self.assertContains(response, "/static/velotrack/img/logo.svg")


class IndexEmptyTest(EmptyDataMixin, SimpleTestCase):
    def test_index_handles_empty_collections(self):
        response = self.client.get(reverse("velotrack:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Результатов пока нет")
        self.assertEqual(response.context["routes_count"], 0)


class RoutesViewTest(WithDataMixin, SimpleTestCase):
    def test_routes_sorted_and_linked(self):
        response = self.client.get(reverse("velotrack:routes"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "velotrack/routes.html")
        self.assertEqual([r["id"] for r in response.context["routes"]], [1, 2])
        self.assertContains(response, 'href="/routes/1/"')
        self.assertContains(response, "badge-asphalt")

    def test_route_detail_shows_ride(self):
        response = self.client.get(reverse("velotrack:route_detail", args=[1]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "velotrack/route_detail.html")
        self.assertContains(response, "Иван М.")
        self.assertContains(response, "15 сентября 2026 г.")
        self.assertEqual(len(response.context["route_rides"]), 1)

    def test_route_detail_without_rides(self):
        response = self.client.get(reverse("velotrack:route_detail", args=[2]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ещё не зарегистрировано")

    def test_route_detail_404(self):
        response = self.client.get(reverse("velotrack:route_detail", args=[999]))
        self.assertEqual(response.status_code, 404)


class RoutesEmptyTest(EmptyDataMixin, SimpleTestCase):
    def test_routes_empty_state(self):
        response = self.client.get(reverse("velotrack:routes"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Маршруты не найдены")

    def test_route_detail_404_when_no_data(self):
        response = self.client.get(reverse("velotrack:route_detail", args=[1]))
        self.assertEqual(response.status_code, 404)


class RidesViewTest(WithDataMixin, SimpleTestCase):
    def test_rides_include_row(self):
        response = self.client.get(reverse("velotrack:rides"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "velotrack/_ride_row.html")
        self.assertContains(response, "Анаэробная")
        self.assertContains(response, "420")


class RidesEmptyTest(EmptyDataMixin, SimpleTestCase):
    def test_rides_empty_state(self):
        response = self.client.get(reverse("velotrack:rides"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Поездки отсутствуют")


class BestViewTest(WithDataMixin, SimpleTestCase):
    def test_best_result(self):
        response = self.client.get(reverse("velotrack:best"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "velotrack/best_result.html")
        self.assertContains(response, "23.31")
        self.assertContains(response, "Иван М.")


class BestEmptyTest(EmptyDataMixin, SimpleTestCase):
    def test_best_empty_state(self):
        response = self.client.get(reverse("velotrack:best"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Результатов пока нет")


class JsonModelUntouchedTest(SimpleTestCase):
    def test_views_read_data_from_json_files(self):
        with mock.patch.object(
            views, "load_data", side_effect=fake_load_data
        ) as loader:
            self.client.get(reverse("velotrack:routes"))
        called_files = [call.args[0] for call in loader.call_args_list]
        self.assertEqual(
            called_files,
            ["data/routes.json", "data/rides.json", "data/results.json"],
        )

    def test_views_do_not_build_html_in_python(self):
        with mock.patch.object(views, "load_data", side_effect=fake_load_data):
            response = self.client.get(reverse("velotrack:routes"))
        self.assertTemplateUsed(response, "velotrack/routes.html")
        for name in ("page", "render_page", "build_html"):
            self.assertFalse(hasattr(views, name))

    def test_json_files_are_valid_lists(self):
        for name in ("routes", "rides", "results"):
            with open(f"data/{name}.json", encoding="utf-8") as handle:
                self.assertIsInstance(json.load(handle), list)
