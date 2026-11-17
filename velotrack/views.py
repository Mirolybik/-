"""Страницы веб-части VeloTrack.

Все данные читаются из базы через Django ORM. Шаблоны и именованные
URL сохранены совместимыми с предыдущей версией проекта.
"""

import logging

from django.db import connection
from django.http import JsonResponse
from django.views.generic import DetailView, ListView, TemplateView, View

from .models import Ride, Route
from .services import DashboardService, ResultService, RideService

logger = logging.getLogger(__name__)


class RecordContextMixin:
    """Добавляет в контекст лучший результат и связанные с ним объекты."""

    def get_record_context(self) -> dict:
        best = ResultService.best()
        best_ride = best.ride if best else None
        best_route = best_ride.route if best_ride else None
        return {
            "best": best,
            "best_ride": best_ride,
            "best_route": best_route,
        }


class IndexView(RecordContextMixin, TemplateView):
    template_name = "velotrack/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(DashboardService.stats())
        context.update(self.get_record_context())
        return context


class RouteListView(ListView):
    model = Route
    template_name = "velotrack/routes.html"
    context_object_name = "routes"

    def get_queryset(self):
        return Route.objects.order_by("distance_km", "id")


class RouteDetailView(DetailView):
    model = Route
    template_name = "velotrack/route_detail.html"
    context_object_name = "route"
    pk_url_kwarg = "route_id"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        rides = (
            Ride.objects.filter(route=self.object)
            .select_related("route", "result")
            .order_by("-date", "-id")
        )
        context["route_rides"] = RideService.decorate(rides)
        return context


class RideListView(ListView):
    model = Ride
    template_name = "velotrack/rides.html"
    context_object_name = "ride_rows"

    def get_queryset(self):
        return (
            Ride.objects.select_related("route", "result", "created_by")
            .order_by("-date", "-id")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["ride_rows"] = RideService.decorate(self.object_list)
        return context


class BestResultView(RecordContextMixin, TemplateView):
    template_name = "velotrack/best_result.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(self.get_record_context())
        return context


class HealthView(View):
    """Healthcheck для Docker/Nginx/систем мониторинга."""

    def get(self, request):
        database_ok = True
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:  # noqa: BLE001 - healthcheck должен вернуть статус
            logger.exception("Healthcheck: база данных недоступна")
            database_ok = False
        payload = {
            "status": "ok" if database_ok else "error",
            "database": "ok" if database_ok else "error",
            "version": "1.0.0",
        }
        return JsonResponse(payload, status=200 if database_ok else 503)
