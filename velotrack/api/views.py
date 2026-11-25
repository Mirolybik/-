"""REST API VeloTrack версии 1 на классовых представлениях."""

from decimal import Decimal

from django.conf import settings
from django.db import IntegrityError, connection, transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from velotrack.models import Result, Ride, Route
from velotrack.services import ResultService

from .auth import BasicAuthenticator
from .http import APIResponse
from .representations import result_data, ride_data, route_data
from .serializers import (
    OrderingSerializer,
    PaginationSerializer,
    RequestPayload,
    ResultSerializer,
    RideSerializer,
    RouteSerializer,
    ValidationFailure,
)
from .throttle import RateLimiter
from .utils import ModelLookup, QueryParams, RecordPermissions


@method_decorator(csrf_exempt, name="dispatch")
class APIView(View):
    """Базовое API-представление.

    Проверяет HTTP-метод, Basic-аутентификацию, права на запись,
    ограничение частоты запросов и преобразует ошибки в JSON.
    """

    allowed_methods = ("GET",)

    def dispatch(self, request, *args, **kwargs):
        allowed = set(self.allowed_methods)
        allowed.add("OPTIONS")
        if "GET" in allowed:
            allowed.add("HEAD")
        self.allowed = allowed

        if request.method == "OPTIONS":
            return APIResponse.json(
                {
                    "methods": sorted(allowed),
                    "authentication": "HTTP Basic для изменения данных",
                },
                headers={"Allow": ", ".join(sorted(allowed))},
            )
        if request.method not in allowed:
            return APIResponse.method_not_allowed(allowed)

        # HEAD обрабатывается как GET: Django/WSGI сам отбросит тело.
        if request.method == "HEAD":
            request.method = "GET"

        user, auth_error = BasicAuthenticator(request).resolve()
        if auth_error:
            return APIResponse.unauthorized(auth_error)

        request.api_basic_used = user is not None
        if user is not None:
            request.user = user

        if request.method not in BasicAuthenticator.SAFE_METHODS:
            if not request.api_basic_used:
                return APIResponse.unauthorized(
                    "Для изменения данных используйте HTTP Basic "
                    "аутентификацию (заголовок Authorization)."
                )
            if not request.user.is_authenticated:
                return APIResponse.unauthorized()

        limited = RateLimiter(request).check()
        if limited is not None:
            return limited

        try:
            return super().dispatch(request, *args, **kwargs)
        except ValidationFailure as exc:
            return APIResponse.validation_error(exc.errors)
        except IntegrityError:
            return APIResponse.error(
                "integrity_error",
                "Операция нарушает ограничения базы данных.",
                status=409,
            )


class IndexAPIView(APIView):
    allowed_methods = ("GET",)

    def get(self, request):
        base = request.build_absolute_uri("/api/v1/")
        return APIResponse.json({
            "name": "VeloTrack API",
            "version": "1.0.0",
            "description": "REST API системы мониторинга велопоездок.",
            "base_url": base,
            "authentication": {
                "read": "без аутентификации",
                "write": "HTTP Basic (username:password)",
            },
            "rate_limit": {
                "requests": settings.API_THROTTLE_REQUESTS,
                "window_seconds": settings.API_THROTTLE_WINDOW,
            },
            "endpoints": {
                "routes": base + "routes/",
                "rides": base + "rides/",
                "results": base + "results/",
                "best": base + "best/",
                "schema": base + "schema/",
                "docs": base + "docs/",
                "health": base + "health/",
            },
        })


class HealthAPIView(APIView):
    allowed_methods = ("GET",)

    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:  # noqa: BLE001 - healthcheck
            return APIResponse.error(
                "database_unavailable",
                "База данных недоступна.",
                status=503,
            )
        return APIResponse.json({
            "status": "ok",
            "database": "ok",
            "version": "1.0.0",
        })


class SchemaAPIView(APIView):
    allowed_methods = ("GET",)

    def get(self, request):
        from .schema import build_schema

        return APIResponse.json(
            build_schema(request),
            headers={
                "Content-Type": (
                    "application/vnd.oai.openapi+json; charset=utf-8"
                )
            },
        )


class DocsAPIView(APIView):
    allowed_methods = ("GET",)

    def get(self, request):
        from .schema import API_ENDPOINTS

        return render(request, "velotrack/api_docs.html", {
            "endpoints": API_ENDPOINTS,
            "schema_url": reverse("api:schema"),
        })


class RouteCollectionAPIView(APIView):
    allowed_methods = ("GET", "POST")

    def get(self, request):
        queryset = Route.objects.all()
        params = QueryParams(request)
        surface = request.GET.get("surface")
        if surface:
            queryset = queryset.filter(surface=params.surface(surface))
        search = request.GET.get("search", "").strip()
        if search:
            queryset = queryset.filter(title__icontains=search)
        min_distance = params.decimal(
            "min_distance", minimum=Decimal("0")
        )
        max_distance = params.decimal(
            "max_distance", minimum=Decimal("0")
        )
        if min_distance is not None:
            queryset = queryset.filter(distance_km__gte=min_distance)
        if max_distance is not None:
            queryset = queryset.filter(distance_km__lte=max_distance)
        if request.GET.get("without_rides") in ("1", "true", "yes"):
            # exclude() оставляет только маршруты без поездок.
            queryset = queryset.exclude(rides__isnull=False)
        available_on = params.date("available_on")
        if available_on is not None:
            # Менеджер RouteQuerySet исключает маршруты с активными
            # поездками на выбранную дату.
            queryset = queryset.available_on(available_on)
        ordering = OrderingSerializer.parse(
            request,
            {"distance_km", "elevation_gain_m", "title", "created_at", "id"},
            "distance_km",
        )
        limit, offset = PaginationSerializer.parse(request)
        return APIResponse.paginated(
            request,
            queryset.order_by(ordering, "id"),
            route_data,
            limit=limit,
            offset=offset,
        )

    def post(self, request):
        payload = RouteSerializer.parse(RequestPayload.json(request))
        route = Route.objects.create(**payload)
        location = request.build_absolute_uri(
            reverse("api:route_detail", args=[route.pk])
        )
        return APIResponse.json(
            route_data(route), status=201, headers={"Location": location}
        )


class RouteDetailAPIView(APIView):
    allowed_methods = ("GET", "PUT", "PATCH", "DELETE")

    @staticmethod
    def _get_route(pk):
        return ModelLookup.get_or_none(Route, pk)

    def get(self, request, pk: int):
        route = self._get_route(pk)
        if route is None:
            return APIResponse.not_found(f"Маршрут с id={pk} не найден.")
        return APIResponse.json(route_data(route))

    def put(self, request, pk: int):
        return self._update(request, pk, partial=False)

    def patch(self, request, pk: int):
        return self._update(request, pk, partial=True)

    def _update(self, request, pk: int, *, partial: bool):
        route = self._get_route(pk)
        if route is None:
            return APIResponse.not_found(f"Маршрут с id={pk} не найден.")
        payload = RouteSerializer.parse(
            RequestPayload.json(request), partial=partial
        )
        for field, value in payload.items():
            setattr(route, field, value)
        route.save()
        return APIResponse.json(route_data(route))

    def delete(self, request, pk: int):
        route = self._get_route(pk)
        if route is None:
            return APIResponse.not_found(f"Маршрут с id={pk} не найден.")
        if not request.user.is_staff:
            return APIResponse.forbidden(
                "Удалять маршруты может только staff-пользователь."
            )
        try:
            route.delete()
        except ProtectedError:
            return APIResponse.conflict(
                "Нельзя удалить маршрут, пока к нему привязаны поездки.",
                {"route_id": route.pk},
            )
        return HttpResponse(status=204)


class RideCollectionAPIView(APIView):
    allowed_methods = ("GET", "POST")

    def get(self, request):
        queryset = Ride.objects.select_related(
            "route", "result", "created_by"
        )
        params = QueryParams(request)
        route_id = params.integer("route_id")
        if route_id is not None:
            queryset = queryset.filter(route_id=route_id)
        surface = request.GET.get("surface")
        if surface:
            # Фильтрация по полю связанной модели: Ride -> Route.
            queryset = queryset.filter(route__surface=params.surface(surface))
        rider = request.GET.get("rider", "").strip()
        if rider:
            queryset = queryset.filter(rider__icontains=rider)
        query = request.GET.get("search", "").strip()
        if query:
            queryset = queryset.filter(
                Q(rider__icontains=query)
                | Q(route__title__icontains=query)
            )
        date_from = params.date("date_from")
        if date_from is not None:
            queryset = queryset.filter(date__gte=date_from)
        date_to = params.date("date_to")
        if date_to is not None:
            queryset = queryset.filter(date__lte=date_to)
        status_value = request.GET.get("status", "").strip()
        if status_value:
            if status_value not in Ride.Status.values:
                raise ValidationFailure({
                    "status": (
                        "Допустимые значения: "
                        + ", ".join(Ride.Status.values)
                        + "."
                    )
                })
            if status_value == Ride.Status.ACTIVE:
                queryset = queryset.active()
            elif status_value == Ride.Status.CANCELLED:
                queryset = queryset.cancelled()
            else:
                queryset = queryset.completed()
        min_speed = params.decimal("min_speed", minimum=Decimal("0"))
        if min_speed is not None:
            # Фильтрация по полю связанной модели: Ride -> Result.
            queryset = queryset.filter(result__avg_speed_kmh__gte=min_speed)
        ordering = OrderingSerializer.parse(
            request,
            {"date", "duration_min", "rider", "created_at", "id"},
            "-date",
        )
        limit, offset = PaginationSerializer.parse(request)
        return APIResponse.paginated(
            request,
            queryset.order_by(ordering, "id"),
            ride_data,
            limit=limit,
            offset=offset,
        )

    def post(self, request):
        payload = RideSerializer.parse(RequestPayload.json(request))
        route_id = payload.pop("route_id")
        avg_hr = payload.pop("avg_hr", None)
        max_hr = payload.pop("max_hr", None)
        route = ModelLookup.get_or_none(Route, route_id)
        if route is None:
            raise ValidationFailure({"route_id": "Маршрут не найден."})

        with transaction.atomic():
            ride = Ride.objects.create(
                route=route,
                created_by=request.user,
                **payload,
            )
            if avg_hr is not None:
                ResultService.create(ride, avg_hr, max_hr)

        location = request.build_absolute_uri(
            reverse("api:ride_detail", args=[ride.pk])
        )
        return APIResponse.json(
            ride_data(ride), status=201, headers={"Location": location}
        )


class RideDetailAPIView(APIView):
    allowed_methods = ("GET", "PUT", "PATCH", "DELETE")

    @staticmethod
    def _get_ride(pk):
        return (
            Ride.objects.select_related("route", "result", "created_by")
            .filter(pk=pk)
            .first()
        )

    def get(self, request, pk: int):
        ride = self._get_ride(pk)
        if ride is None:
            return APIResponse.not_found(f"Поездка с id={pk} не найдена.")
        return APIResponse.json(ride_data(ride))

    def put(self, request, pk: int):
        return self._update(request, pk, partial=False)

    def patch(self, request, pk: int):
        return self._update(request, pk, partial=True)

    def _update(self, request, pk: int, *, partial: bool):
        ride = self._get_ride(pk)
        if ride is None:
            return APIResponse.not_found(f"Поездка с id={pk} не найдена.")
        if not RecordPermissions.can_modify_ride(request.user, ride):
            return APIResponse.forbidden("Можно изменять только свои поездки.")

        payload = RideSerializer.parse(
            RequestPayload.json(request), partial=partial
        )
        route_id = payload.pop("route_id", None)
        avg_hr = payload.pop("avg_hr", None)
        max_hr = payload.pop("max_hr", None)

        if route_id is not None:
            route = ModelLookup.get_or_none(Route, route_id)
            if route is None:
                raise ValidationFailure({"route_id": "Маршрут не найден."})
            ride.route = route

        route_or_duration_changed = (
            "duration_min" in payload or route_id is not None
        )
        for field, value in payload.items():
            setattr(ride, field, value)

        with transaction.atomic():
            ride.save()
            result = getattr(ride, "result", None)
            if result is not None and (
                route_or_duration_changed or avg_hr is not None
            ):
                ResultService.recalculate(
                    result, avg_hr=avg_hr, max_hr=max_hr
                )
            elif result is None and avg_hr is not None:
                ResultService.create(ride, avg_hr, max_hr)

        ride = self._get_ride(ride.pk)
        return APIResponse.json(ride_data(ride))

    def delete(self, request, pk: int):
        ride = self._get_ride(pk)
        if ride is None:
            return APIResponse.not_found(f"Поездка с id={pk} не найдена.")
        if not RecordPermissions.can_modify_ride(request.user, ride):
            return APIResponse.forbidden("Можно изменять только свои поездки.")
        ride.delete()
        return HttpResponse(status=204)


class BestAPIView(APIView):
    allowed_methods = ("GET",)

    def get(self, request):
        result = ResultService.best()
        if result is None:
            return APIResponse.json({
                "best": None,
                "ride": None,
                "route": None,
            })
        return APIResponse.json({
            "best": result_data(result),
            "ride": ride_data(result.ride),
            "route": route_data(result.ride.route),
        })


class ResultCollectionAPIView(APIView):
    allowed_methods = ("GET", "POST")

    def get(self, request):
        queryset = Result.objects.select_related("ride__route")
        params = QueryParams(request)
        ride_id = params.integer("ride_id")
        if ride_id is not None:
            queryset = queryset.filter(ride_id=ride_id)
        route_id = params.integer("route_id")
        if route_id is not None:
            # Фильтрация по связанной модели: Result -> Ride -> Route.
            queryset = queryset.filter(ride__route_id=route_id)
        min_speed = params.decimal("min_speed", minimum=Decimal("0"))
        max_speed = params.decimal("max_speed", minimum=Decimal("0"))
        if min_speed is not None:
            queryset = queryset.filter(avg_speed_kmh__gte=min_speed)
        if max_speed is not None:
            queryset = queryset.filter(avg_speed_kmh__lte=max_speed)
        ordering = OrderingSerializer.parse(
            request,
            {
                "avg_speed_kmh",
                "avg_hr",
                "max_hr",
                "calories",
                "created_at",
                "id",
            },
            "-avg_speed_kmh",
        )
        limit, offset = PaginationSerializer.parse(request)
        return APIResponse.paginated(
            request,
            queryset.order_by(ordering, "id"),
            result_data,
            limit=limit,
            offset=offset,
        )

    def post(self, request):
        payload = ResultSerializer.parse(RequestPayload.json(request))
        ride_id = payload.pop("ride_id")
        ride = ModelLookup.get_or_none(Ride, ride_id)
        if ride is None:
            raise ValidationFailure({"ride_id": "Поездка не найдена."})
        if getattr(ride, "result", None) is not None:
            return APIResponse.conflict(
                "Для этой поездки результат уже рассчитан.",
                {"ride_id": ride_id},
            )
        result = ResultService.create(
            ride, payload["avg_hr"], payload["max_hr"]
        )
        location = request.build_absolute_uri(
            reverse("api:result_detail", args=[result.pk])
        )
        return APIResponse.json(
            result_data(result), status=201, headers={"Location": location}
        )


class ResultDetailAPIView(APIView):
    allowed_methods = ("GET", "PUT", "PATCH", "DELETE")

    @staticmethod
    def _get_result(pk):
        return (
            Result.objects.select_related(
                "ride__route", "ride__created_by"
            )
            .filter(pk=pk)
            .first()
        )

    def get(self, request, pk: int):
        result = self._get_result(pk)
        if result is None:
            return APIResponse.not_found(f"Результат с id={pk} не найден.")
        return APIResponse.json(result_data(result))

    def put(self, request, pk: int):
        return self._update(request, pk, partial=False)

    def patch(self, request, pk: int):
        return self._update(request, pk, partial=True)

    def _update(self, request, pk: int, *, partial: bool):
        result = self._get_result(pk)
        if result is None:
            return APIResponse.not_found(f"Результат с id={pk} не найден.")
        if not RecordPermissions.can_modify_result(request.user, result):
            return APIResponse.forbidden(
                "Можно изменять только результаты своих поездок."
            )

        payload = ResultSerializer.parse(
            RequestPayload.json(request), partial=partial
        )
        ride_id = payload.pop("ride_id", None)
        if ride_id is not None and ride_id != result.ride_id:
            raise ValidationFailure({
                "ride_id": "Нельзя перенести результат на другую поездку."
            })
        ResultService.recalculate(result, **payload)
        return APIResponse.json(result_data(result))

    def delete(self, request, pk: int):
        result = self._get_result(pk)
        if result is None:
            return APIResponse.not_found(f"Результат с id={pk} не найден.")
        if not RecordPermissions.can_modify_result(request.user, result):
            return APIResponse.forbidden(
                "Можно изменять только результаты своих поездок."
            )
        result.delete()
        return HttpResponse(status=204)
