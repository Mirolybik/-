"""Административная панель пользовательской модели."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from velotrack.models import Ride

from .models import User


class UserRideInline(admin.TabularInline):
    """Поездки, созданные пользователем."""

    model = Ride
    fk_name = "created_by"
    extra = 0
    can_delete = False
    fields = ("date", "rider", "route", "duration_min", "status")
    ordering = ("-date", "-id")
    show_change_link = True


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    """Стандартная админка UserAdmin с именем и списком поездок."""

    list_display = (
        "id",
        "username",
        "name",
        "email",
        "is_staff",
        "is_active",
        "groups_total",
    )
    list_display_links = ("id", "username")
    search_fields = ("username", "name", "email")
    ordering = ("username",)
    list_per_page = 20
    inlines = (UserRideInline,)
    fieldsets = UserAdmin.fieldsets + (
        (
            "Дополнительная информация",
            {"fields": ("name",)},
        ),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Дополнительная информация",
            {"fields": ("name", "email")},
        ),
    )

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .prefetch_related("groups")
        )

    @admin.display(description="Групп")
    def groups_total(self, obj) -> int:
        return obj.groups.count()
