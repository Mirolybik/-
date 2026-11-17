"""Вспомогательные классы REST API: фильтры, поиск и права."""

from datetime import date
from decimal import Decimal, InvalidOperation

from .serializers import SURFACE_ALIASES, SURFACE_VALUES, ValidationFailure


class QueryParams:
    """Разбор и проверка GET-параметров запроса."""

    def __init__(self, request):
        self.request = request

    def decimal(
        self,
        name: str,
        *,
        minimum: Decimal | None = None,
        maximum: Decimal | None = None,
    ) -> Decimal | None:
        raw = self.request.GET.get(name)
        if raw in (None, ""):
            return None
        try:
            value = Decimal(raw)
        except (InvalidOperation, ValueError):
            raise ValidationFailure({name: "Ожидалось число."}) from None
        if not value.is_finite():
            raise ValidationFailure({name: "Ожидалось конечное число."})
        if minimum is not None and value < minimum:
            raise ValidationFailure({
                name: f"Минимальное значение — {minimum}."
            })
        if maximum is not None and value > maximum:
            raise ValidationFailure({
                name: f"Максимальное значение — {maximum}."
            })
        return value

    def integer(self, name: str) -> int | None:
        raw = self.request.GET.get(name)
        if not raw:
            return None
        try:
            return int(raw)
        except (TypeError, ValueError):
            raise ValidationFailure({
                name: "Ожидалось целое число."
            }) from None

    def date(self, name: str) -> date | None:
        raw = self.request.GET.get(name)
        if not raw:
            return None
        try:
            return date.fromisoformat(raw)
        except ValueError:
            raise ValidationFailure({
                name: "Ожидалась дата в формате ГГГГ-ММ-ДД."
            }) from None

    @staticmethod
    def surface(value: str) -> str:
        normalized = SURFACE_ALIASES.get(value.strip().lower(), value.strip())
        if normalized not in SURFACE_VALUES:
            raise ValidationFailure({
                "surface": (
                    "Допустимые значения: "
                    + ", ".join(sorted(SURFACE_VALUES))
                    + " (или asphalt, gravel, ground, other)."
                )
            })
        return normalized


class ModelLookup:
    """Поиск объекта по первичному ключу без исключения."""

    @staticmethod
    def get_or_none(model, pk):
        try:
            return model.objects.get(pk=pk)
        except model.DoesNotExist:
            return None


class RecordPermissions:
    """Правила изменения поездок и результатов."""

    @staticmethod
    def can_modify_ride(user, ride) -> bool:
        """Владелец поездки или staff. Импортированные поездки без владельца
        может изменять любой аутентифицированный пользователь."""
        return (
            user.is_staff
            or ride.created_by_id is None
            or ride.created_by_id == user.pk
        )

    @classmethod
    def can_modify_result(cls, user, result) -> bool:
        return cls.can_modify_ride(user, result.ride)
