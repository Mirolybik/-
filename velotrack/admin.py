"""Настройка административной панели VeloTrack.

В PR10 админка используется как основной инструмент работы с данными:
настроены столбцы, поиск, фильтры, сортировка, inline-связи, массовые
действия и поля только для чтения.
"""

from django.contrib import admin
from django.db.models import Count

from .models import Result, Ride, Route
from .services import ResultService


class ResultInline(admin.StackedInline):
    """Результат поездки внутри карточки поездки."""

    model = Result
    extra = 0
    can_delete = False
    fields = ("avg_speed_kmh", "avg_hr", "max_hr", "hr_zone", "calories")
    readonly_fields = ("avg_speed_kmh", "avg_hr", "max_hr", "hr_zone", "calories")


class RideInline(admin.TabularInline):
    """Поездки внутри карточки маршрута.

    Это обратная сторона связи ``Ride.route`` (``related_name="rides"``):
    администратор видит все поездки маршрута, не переходя в отдельный раздел.
    """

    model = Ride
    fk_name = "route"
    extra = 1
    can_delete = False
    fields = ("date", "rider", "duration_min", "status")
    ordering = ("-date", "-id")
    show_change_link = True


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "slug",
        "distance_km",
        "elevation_gain_m",
        "surface",
        "is_long",
        "rides_total",
    )
    list_display_links = ("id", "title")
    list_editable = ("elevation_gain_m",)
    list_filter = ("surface", "is_long")
    search_fields = ("title", "slug")
    ordering = ("distance_km", "id")
    list_per_page = 20
    readonly_fields = ("slug", "is_long", "created_at", "updated_at")
    inlines = (RideInline,)

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset.annotate(rides_total=Count("rides", distinct=True))

    @admin.display(description="Поездок")
    def rides_total(self, obj) -> int:
        """Число поездок маршрута, посчитанное одним annotate-запросом."""
        return obj.rides_total


@admin.register(Ride)
class RideAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "date",
        "rider",
        "route",
        "status",
        "duration_min",
        "has_result",
        "created_by",
    )
    list_display_links = ("id", "rider")
    list_editable = ("status",)
    list_filter = ("status", "date", "route__surface")
    search_fields = ("rider", "route__title", "route__slug")
    autocomplete_fields = ("route",)
    date_hierarchy = "date"
    ordering = ("-date", "-id")
    list_per_page = 20
    inlines = (ResultInline,)
    readonly_fields = ("created_at", "updated_at")
    actions = ("mark_active", "mark_cancelled", "mark_completed")

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset.select_related("route", "result", "created_by")

    @admin.display(boolean=True, description="Результат")
    def has_result(self, obj) -> bool:
        return getattr(obj, "result", None) is not None

    @admin.action(description="Отметить выбранные поездки активными")
    def mark_active(self, request, queryset):
        updated = queryset.update(status=Ride.Status.ACTIVE)
        self.message_user(request, f"Активными отмечено: {updated}.")

    @admin.action(description="Отметить выбранные поездки отменёнными")
    def mark_cancelled(self, request, queryset):
        updated = queryset.update(status=Ride.Status.CANCELLED)
        self.message_user(request, f"Отменено: {updated}.")

    @admin.action(description="Отметить выбранные поездки завершёнными")
    def mark_completed(self, request, queryset):
        updated = queryset.update(status=Ride.Status.COMPLETED)
        self.message_user(request, f"Завершено: {updated}.")


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "ride",
        "avg_speed_kmh",
        "avg_hr",
        "max_hr",
        "hr_zone",
        "calories",
    )
    list_filter = ("hr_zone",)
    search_fields = ("ride__rider", "ride__route__title")
    ordering = ("-avg_speed_kmh", "id")
    list_per_page = 20
    readonly_fields = ("created_at", "updated_at")

    def save_model(self, request, obj, form, change):
        if obj.ride_id and obj.avg_hr and obj.max_hr:
            values = ResultService.build_values(obj.ride, obj.avg_hr, obj.max_hr)
            for field, value in values.items():
                setattr(obj, field, value)
        super().save_model(request, obj, form, change)
