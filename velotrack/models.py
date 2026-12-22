"""Модели предметной области VeloTrack.

Схема нормализована до 3НФ:

* ``Route`` — независимый справочник маршрутов;
* ``Ride`` — факт поездки, ссылается на маршрут;
* ``Result`` — расчётные показатели поездки, связаны с ней один-к-одному.

Расчётные поля (средняя скорость, пульсовая зона, калории) хранятся в
``Result``, чтобы не пересчитывать их при каждом чтении. Индексы и
ограничения БД описаны в ``Meta``.
"""

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Case, F, Q, Value, When
from django.urls import reverse

from .utils import translit_slug


class RideStatus(models.TextChoices):
    """Статусы поездки, общие для модели, менеджера и API."""

    ACTIVE = "active", "Активна"
    CANCELLED = "cancelled", "Отменена"
    COMPLETED = "completed", "Завершена"


class RouteQuerySet(models.QuerySet):
    """Повторно используемые запросы по маршрутам."""

    def available_on(self, day):
        """Маршруты без активных поездок на указанную дату."""
        busy = Ride.objects.filter(
            date=day, status=RideStatus.ACTIVE
        ).values("route_id")
        return self.exclude(pk__in=busy)


class RideQuerySet(models.QuerySet):
    """Повторно используемые запросы по поездкам."""

    def active(self):
        return self.filter(status=RideStatus.ACTIVE)

    def cancelled(self):
        return self.filter(status=RideStatus.CANCELLED)

    def completed(self):
        return self.filter(status=RideStatus.COMPLETED)

    def for_date(self, day):
        return self.filter(date=day)

    def with_results(self):
        return self.filter(result__isnull=False)

    def without_results(self):
        return self.filter(result__isnull=True)

    def fast(self, min_speed=Decimal("20.00")):
        return self.filter(result__avg_speed_kmh__gte=min_speed)


class Route(models.Model):
    """Маршрут для велопоездок."""

    class Surface(models.TextChoices):
        ASPHALT = "Асфальт", "Асфальт"
        GRAVEL = "Гравий", "Гравий"
        GROUND = "Грунт", "Грунт"
        OTHER = "Другое", "Другое"

    title = models.CharField("название", max_length=120)
    slug = models.SlugField(
        "slug",
        max_length=160,
        unique=True,
        blank=True,
        default="",
        help_text="Формируется автоматически из названия.",
    )
    distance_km = models.DecimalField(
        "дистанция, км",
        max_digits=7,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    elevation_gain_m = models.PositiveIntegerField(
        "набор высоты, м",
        default=0,
        validators=[MinValueValidator(0)],
    )
    is_long = models.GeneratedField(
        expression=Case(
            When(distance_km__gte=Decimal("20"), then=Value(True)),
            default=Value(False),
        ),
        output_field=models.BooleanField(),
        db_persist=True,
        verbose_name="длинный маршрут",
    )
    surface = models.CharField(
        "покрытие",
        max_length=20,
        choices=Surface.choices,
        default=Surface.ASPHALT,
    )
    created_at = models.DateTimeField("создан", auto_now_add=True)
    updated_at = models.DateTimeField("обновлён", auto_now=True)

    objects = RouteQuerySet.as_manager()

    class Meta:
        verbose_name = "маршрут"
        verbose_name_plural = "маршруты"
        ordering = ("distance_km", "id")
        indexes = [
            models.Index(fields=["distance_km"], name="route_distance_idx"),
            models.Index(fields=["elevation_gain_m"], name="route_elevation_idx"),
            models.Index(fields=["surface"], name="route_surface_idx"),
            models.Index(fields=["title"], name="route_title_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(distance_km__gt=0),
                name="route_distance_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.distance_km} км)"

    def save(self, *args, **kwargs):
        """Автоматически заполняет slug до первого сохранения."""
        if not self.slug:
            base = translit_slug(self.title) or "route"
            candidate = base
            index = 2
            while (
                Route.objects.exclude(pk=self.pk)
                .filter(slug=candidate)
                .exists()
            ):
                suffix = f"-{index}"
                candidate = f"{base[: 160 - len(suffix)]}{suffix}"
                index += 1
            self.slug = candidate
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("velotrack:route_detail", kwargs={"slug": self.slug})

    @property
    def surface_slug(self) -> str:
        """CSS-суффикс покрытия, используемый шаблонами."""
        return {
            self.Surface.ASPHALT: "asphalt",
            self.Surface.GRAVEL: "gravel",
            self.Surface.GROUND: "ground",
        }.get(self.surface, "other")


class Ride(models.Model):
    """Зарегистрированная поездка по маршруту."""

    Status = RideStatus

    route = models.ForeignKey(
        Route,
        on_delete=models.PROTECT,
        related_name="rides",
        verbose_name="маршрут",
    )
    rider = models.CharField("райдер", max_length=80)
    date = models.DateField("дата поездки")
    duration_min = models.PositiveIntegerField(
        "длительность, мин",
        validators=[MinValueValidator(1)],
    )
    status = models.CharField(
        "статус",
        max_length=20,
        choices=RideStatus.choices,
        default=RideStatus.ACTIVE,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="velotrack_rides",
        verbose_name="создал",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField("создана", auto_now_add=True)
    updated_at = models.DateTimeField("обновлена", auto_now=True)

    objects = RideQuerySet.as_manager()

    class Meta:
        verbose_name = "поездка"
        verbose_name_plural = "поездки"
        ordering = ("-date", "-id")
        indexes = [
            models.Index(fields=["date"], name="ride_date_idx"),
            models.Index(fields=["rider"], name="ride_rider_idx"),
            models.Index(fields=["status"], name="ride_status_idx"),
            models.Index(fields=["route", "date"], name="ride_route_date_idx"),
            models.Index(fields=["created_by"], name="ride_created_by_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(duration_min__gt=0),
                name="ride_duration_positive",
            ),
        ]
        permissions = [
            ("cancel_ride", "Может отменять любые поездки"),
        ]

    def __str__(self) -> str:
        return f"Поездка #{self.pk} — {self.rider} ({self.date})"

    def get_absolute_url(self) -> str:
        return reverse("velotrack:ride_detail", kwargs={"pk": self.pk})

    def cancel(self):
        """Отменяет поездку изменением статуса, не удаляя запись."""
        if self.status != RideStatus.CANCELLED:
            self.status = RideStatus.CANCELLED
            self.save(update_fields=["status", "updated_at"])
        return self.status


class Result(models.Model):
    """Расчётный результат поездки и телеметрия пульса."""

    ride = models.OneToOneField(
        Ride,
        on_delete=models.CASCADE,
        related_name="result",
        verbose_name="поездка",
    )
    avg_speed_kmh = models.DecimalField(
        "средняя скорость, км/ч",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    avg_hr = models.PositiveSmallIntegerField(
        "средний пульс",
        validators=[MinValueValidator(30)],
    )
    max_hr = models.PositiveSmallIntegerField(
        "максимальный пульс",
        validators=[MinValueValidator(30)],
    )
    hr_zone = models.CharField("пульсовая зона", max_length=80)
    calories = models.PositiveIntegerField(
        "калории",
        validators=[MinValueValidator(0)],
    )
    created_at = models.DateTimeField("рассчитан", auto_now_add=True)
    updated_at = models.DateTimeField("обновлён", auto_now=True)

    class Meta:
        verbose_name = "результат"
        verbose_name_plural = "результаты"
        ordering = ("-avg_speed_kmh", "id")
        indexes = [
            models.Index(fields=["avg_speed_kmh"], name="result_speed_idx"),
            models.Index(fields=["hr_zone"], name="result_zone_idx"),
            models.Index(fields=["ride"], name="result_ride_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(avg_hr__lte=F("max_hr")),
                name="result_avg_hr_lte_max_hr",
            ),
        ]

    def clean(self) -> None:
        if self.avg_hr and self.max_hr and self.avg_hr > self.max_hr:
            raise ValidationError({
                "avg_hr": "Средний пульс не может быть выше максимального."
            })

    def __str__(self) -> str:
        return f"Результат поездки #{self.ride_id}: {self.avg_speed_kmh} км/ч"
