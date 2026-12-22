"""Страницы веб-части VeloTrack.

Все данные читаются из базы через Django ORM. Шаблоны и именованные
URL сохранены совместимыми с предыдущей версией проекта.
"""

import logging
from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Avg, Count, F
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import (
    CreateView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
    View,
)

from .forms import RideForm
from .models import Ride, Route
from .services import DashboardService, ResultService, RideService

logger = logging.getLogger(__name__)


def can_change_any_ride(user) -> bool:
    """Может ли пользователь редактировать любые поездки."""
    return user.is_authenticated and (
        user.is_superuser or user.has_perm("velotrack.change_ride")
    )


def can_cancel_any_ride(user) -> bool:
    """Может ли пользователь отменять любые поездки."""
    return user.is_authenticated and (
        user.is_superuser or user.has_perm("velotrack.cancel_ride")
    )


class SafePaginationMixin:
    """Пагинация через Paginator.get_page().

    В отличие от стандартного ListView, нечисловой или выходящий за границы
    номер страницы не даёт 404: возвращается первая или последняя страница.
    """

    page_kwarg = "page"

    def paginate_queryset(self, queryset, page_size):
        paginator = Paginator(
            queryset,
            page_size,
            orphans=self.get_paginate_orphans(),
            allow_empty_first_page=self.get_allow_empty(),
        )
        page_obj = paginator.get_page(
            self.request.GET.get(self.page_kwarg, 1)
        )
        return (
            paginator,
            page_obj,
            page_obj.object_list,
            page_obj.has_other_pages(),
        )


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
        context.update(DashboardService.status_stats())
        context["status_groups"] = DashboardService.status_groups()
        context.update(self.get_record_context())
        return context


class RouteListView(SafePaginationMixin, ListView):
    model = Route
    template_name = "velotrack/routes.html"
    context_object_name = "routes"
    paginate_by = 5

    ORDERING_FIELDS = {
        "distance_km": "дистанции",
        "elevation_gain_m": "набору высоты",
        "title": "названию",
        "rides_count": "количеству поездок",
        "avg_speed": "средней скорости",
    }

    def get_queryset(self):
        queryset = Route.objects.annotate(
            rides_count=Count("rides", distinct=True),
            avg_speed=Avg("rides__result__avg_speed_kmh"),
            climb_per_km=F("elevation_gain_m") / F("distance_km"),
        )
        self.filter_errors = []

        surface = self.request.GET.get("surface", "").strip()
        if surface:
            if surface in set(Route.Surface.values):
                queryset = queryset.filter(surface=surface)
            else:
                self.filter_errors.append("Неизвестный тип покрытия.")

        search = self.request.GET.get("search", "").strip()
        if search:
            queryset = queryset.filter(title__icontains=search)

        for param, lookup in (
            ("min_distance", "distance_km__gte"),
            ("max_distance", "distance_km__lte"),
        ):
            raw = self.request.GET.get(param, "").strip()
            if not raw:
                continue
            try:
                value = Decimal(raw.replace(",", "."))
                if not value.is_finite() or value < 0:
                    raise InvalidOperation
            except (InvalidOperation, ValueError):
                self.filter_errors.append(
                    "Дистанция должна быть неотрицательным числом."
                )
                continue
            queryset = queryset.filter(**{lookup: value})

        if self.request.GET.get("without_rides") == "1":
            # exclude() оставляет маршруты, у которых нет ни одной поездки.
            queryset = queryset.exclude(rides__isnull=False)

        available_on = self._parse_available_on()
        if available_on is not None:
            # Маршруты без активных поездок на выбранную дату.
            queryset = queryset.available_on(available_on)

        ordering = self._get_ordering()
        return queryset.order_by(ordering, "id")

    def _parse_available_on(self):
        raw = self.request.GET.get("available_on", "").strip()
        if not raw:
            return None
        try:
            return date.fromisoformat(raw)
        except ValueError:
            self.filter_errors.append(
                "Дата должна быть в формате ГГГГ-ММ-ДД."
            )
            return None

    def _get_ordering(self) -> str:
        ordering = self.request.GET.get("ordering", "distance_km").strip()
        field = ordering[1:] if ordering.startswith("-") else ordering
        if field not in self.ORDERING_FIELDS:
            self.filter_errors.append("Неизвестное поле сортировки.")
            return "distance_km"
        return ordering

    def _ordering_choices(self) -> list[tuple[str, str]]:
        """Пары «значение для GET — подпись» для обоих направлений."""
        choices = []
        for field, label in self.ORDERING_FIELDS.items():
            choices.append((field, f"{label} ↑"))
            choices.append((f"-{field}", f"{label} ↓"))
        return choices

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "filter_error": " ".join(self.filter_errors),
            "search": self.request.GET.get("search", ""),
            "surface": self.request.GET.get("surface", ""),
            "min_distance": self.request.GET.get("min_distance", ""),
            "max_distance": self.request.GET.get("max_distance", ""),
            "without_rides": self.request.GET.get("without_rides") == "1",
            "available_on": self.request.GET.get("available_on", ""),
            "ordering": self.request.GET.get("ordering", "distance_km"),
            "surface_choices": Route.Surface.choices,
            "ordering_choices": self._ordering_choices(),
        })
        return context


class RouteDetailView(DetailView):
    model = Route
    template_name = "velotrack/route_detail.html"
    context_object_name = "route"
    pk_url_kwarg = "route_id"
    slug_url_kwarg = "slug"

    def get_object(self, queryset=None):
        if "slug" in self.kwargs:
            return get_object_or_404(Route, slug=self.kwargs["slug"])
        return get_object_or_404(Route, pk=self.kwargs["route_id"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        rides = (
            Ride.objects.filter(route=self.object)
            .select_related("route", "result")
            .order_by("-date", "-id")
        )
        context["route_rides"] = RideService.decorate(rides)
        return context


class RideListView(SafePaginationMixin, ListView):
    model = Ride
    template_name = "velotrack/rides.html"
    context_object_name = "ride_rows"
    paginate_by = 10

    ORDERING_FIELDS = {
        "date": "дате",
        "duration_min": "длительности",
        "rider": "райдеру",
        "route__title": "маршруту",
        "result__avg_speed_kmh": "средней скорости",
    }

    def get_queryset(self):
        queryset = Ride.objects.select_related(
            "route", "result", "created_by"
        )
        self.filter_errors = []

        rider = self.request.GET.get("rider", "").strip()
        if rider:
            queryset = queryset.filter(rider__icontains=rider)

        route_id = self.request.GET.get("route", "").strip()
        if route_id:
            try:
                route_id = int(route_id)
                if route_id < 1:
                    raise ValueError
            except ValueError:
                self.filter_errors.append(
                    "Маршрут должен быть указан целым положительным числом."
                )
            else:
                queryset = queryset.filter(route_id=route_id)

        date_from = self._parse_filter_date("date_from")
        if date_from is not None:
            queryset = queryset.filter(date__gte=date_from)

        date_to = self._parse_filter_date("date_to")
        if date_to is not None:
            queryset = queryset.filter(date__lte=date_to)

        status = self.request.GET.get("status", "").strip()
        if status:
            if status == Ride.Status.ACTIVE:
                queryset = queryset.active()
            elif status == Ride.Status.CANCELLED:
                queryset = queryset.cancelled()
            elif status == Ride.Status.COMPLETED:
                queryset = queryset.completed()
            else:
                self.filter_errors.append("Неизвестный статус поездки.")

        has_result = self.request.GET.get("has_result", "").strip()
        if has_result == "yes":
            # exclude() убирает поездки без результата.
            queryset = queryset.exclude(result__isnull=True)
        elif has_result == "no":
            queryset = queryset.filter(result__isnull=True)
        elif has_result:
            self.filter_errors.append("Неизвестный фильтр по результату.")

        min_speed = self._parse_min_speed()
        if min_speed is not None:
            # Фильтрация по полю связанной модели Ride -> Result.
            queryset = queryset.filter(
                result__avg_speed_kmh__gte=min_speed
            )

        ordering = self._get_ordering()
        return queryset.order_by(ordering, "id")

    def _parse_filter_date(self, name: str):
        raw = self.request.GET.get(name, "").strip()
        if not raw:
            return None
        try:
            return date.fromisoformat(raw)
        except ValueError:
            self.filter_errors.append(
                "Дата должна быть в формате ГГГГ-ММ-ДД."
            )
            return None

    def _parse_min_speed(self):
        raw = self.request.GET.get("min_speed", "").strip()
        if not raw:
            return None
        try:
            value = Decimal(raw.replace(",", "."))
            if not value.is_finite() or value < 0:
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            self.filter_errors.append(
                "Минимальная скорость должна быть неотрицательным числом."
            )
            return None
        return value

    def _get_ordering(self) -> str:
        ordering = self.request.GET.get("ordering", "-date").strip()
        field = ordering[1:] if ordering.startswith("-") else ordering
        if field not in self.ORDERING_FIELDS:
            self.filter_errors.append("Неизвестное поле сортировки.")
            return "-date"
        return ordering

    def _ordering_choices(self) -> list[tuple[str, str]]:
        choices = []
        for field, label in self.ORDERING_FIELDS.items():
            choices.append((field, f"{label} ↑"))
            choices.append((f"-{field}", f"{label} ↓"))
        return choices

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["ride_rows"] = RideService.decorate(context["object_list"])
        context.update({
            "filter_error": " ".join(self.filter_errors),
            "rider": self.request.GET.get("rider", ""),
            "route_id": self.request.GET.get("route", ""),
            "date_from": self.request.GET.get("date_from", ""),
            "date_to": self.request.GET.get("date_to", ""),
            "status": self.request.GET.get("status", ""),
            "status_choices": Ride.Status.choices,
            "has_result": self.request.GET.get("has_result", ""),
            "min_speed": self.request.GET.get("min_speed", ""),
            "ordering": self.request.GET.get("ordering", "-date"),
            "routes": Route.objects.order_by("title"),
            "ordering_choices": self._ordering_choices(),
        })
        return context


class MyRideListView(LoginRequiredMixin, RideListView):
    """Список поездок текущего пользователя."""

    page_title = "Мои поездки"

    def get_queryset(self):
        return super().get_queryset().filter(created_by=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = self.page_title
        context["my_rides"] = True
        return context


class RideDetailView(LoginRequiredMixin, DetailView):
    """Карточка поездки, доступная владельцу или менеджеру."""

    model = Ride
    template_name = "velotrack/ride_detail.html"
    context_object_name = "ride"

    def get_queryset(self):
        queryset = Ride.objects.select_related(
            "route", "result", "created_by"
        )
        if can_change_any_ride(self.request.user):
            return queryset
        return queryset.filter(created_by=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["result"] = getattr(self.object, "result", None)
        return context


class RideCreateView(LoginRequiredMixin, CreateView):
    """Создание поездки с автоматическим назначением владельца."""

    model = Ride
    form_class = RideForm
    template_name = "velotrack/ride_form.html"
    success_url = reverse_lazy("velotrack:my_rides")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        conflict = Ride.objects.active().filter(
            route=form.instance.route,
            date=form.instance.date,
        )
        if conflict.exists():
            form.add_error(
                None,
                "На этот маршрут и дату уже есть активная поездка.",
            )
            return self.form_invalid(form)
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form_title"] = "Новая поездка"
        return context


class RideUpdateView(LoginRequiredMixin, UpdateView):
    """Редактирование своей поездки."""

    model = Ride
    form_class = RideForm
    template_name = "velotrack/ride_form.html"
    success_url = reverse_lazy("velotrack:my_rides")

    def get_queryset(self):
        queryset = Ride.objects.active()
        if can_change_any_ride(self.request.user):
            return queryset
        return queryset.filter(created_by=self.request.user)

    def form_valid(self, form):
        conflict = Ride.objects.active().filter(
            route=form.instance.route,
            date=form.instance.date,
        ).exclude(pk=self.object.pk)
        if conflict.exists():
            form.add_error(
                None,
                "На этот маршрут и дату уже есть активная поездка.",
            )
            return self.form_invalid(form)
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form_title"] = "Редактирование поездки"
        return context


class RideCancelView(LoginRequiredMixin, View):
    """Отмена поездки изменением статуса, без удаления записи."""

    def post(self, request, pk):
        queryset = Ride.objects.active()
        if not can_cancel_any_ride(request.user):
            queryset = queryset.filter(created_by=request.user)
        ride = get_object_or_404(queryset, pk=pk)
        ride.cancel()
        messages.success(request, "Поездка отменена.")
        return redirect("velotrack:my_rides")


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
