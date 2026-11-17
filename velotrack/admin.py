from django.contrib import admin

from .models import Result, Ride, Route
from .services import ResultService


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "distance_km", "elevation_gain_m", "surface")
    list_filter = ("surface",)
    search_fields = ("title",)
    ordering = ("distance_km", "id")


class ResultInline(admin.StackedInline):
    model = Result
    extra = 0
    can_delete = False
    fields = ("avg_speed_kmh", "avg_hr", "max_hr", "hr_zone", "calories")
    readonly_fields = ("avg_speed_kmh", "avg_hr", "max_hr", "hr_zone", "calories")


@admin.register(Ride)
class RideAdmin(admin.ModelAdmin):
    list_display = (
        "id", "date", "rider", "route", "duration_min", "created_by",
    )
    list_filter = ("date", "route__surface")
    search_fields = ("rider", "route__title")
    autocomplete_fields = ("route",)
    date_hierarchy = "date"
    inlines = (ResultInline,)


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = (
        "id", "ride", "avg_speed_kmh", "avg_hr", "max_hr", "hr_zone",
        "calories",
    )
    list_filter = ("hr_zone",)
    search_fields = ("ride__rider", "ride__route__title")
    readonly_fields = ("created_at", "updated_at")

    def save_model(self, request, obj, form, change):
        if obj.ride_id and obj.avg_hr and obj.max_hr:
            values = ResultService.build_values(obj.ride, obj.avg_hr, obj.max_hr)
            for field, value in values.items():
                setattr(obj, field, value)
        super().save_model(request, obj, form, change)
