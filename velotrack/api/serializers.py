"""Валидация входных данных REST API без внешних зависимостей."""

import json
from datetime import date
from decimal import Decimal, InvalidOperation

from velotrack.models import Ride, Route


class ValidationFailure(Exception):
    """Ошибка валидации с разбивкой по полям."""

    def __init__(self, errors: dict[str, str]):
        super().__init__("Ошибка валидации")
        self.errors = errors


SURFACE_ALIASES = {
    "asphalt": Route.Surface.ASPHALT.value,
    "gravel": Route.Surface.GRAVEL.value,
    "ground": Route.Surface.GROUND.value,
    "other": Route.Surface.OTHER.value,
}
SURFACE_VALUES = {value for value, _ in Route.Surface.choices}


class RequestPayload:
    """Разбор тела JSON-запроса."""

    @staticmethod
    def json(request) -> dict:
        if not request.body:
            raise ValidationFailure({
                "body": "Тело запроса не может быть пустым."
            })
        content_type = request.content_type or ""
        if "application/json" not in content_type:
            raise ValidationFailure({
                "body": "Ожидался Content-Type: application/json."
            })
        try:
            data = json.loads(request.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValidationFailure({"body": "Некорректный JSON."}) from None
        if not isinstance(data, dict):
            raise ValidationFailure({"body": "Ожидался JSON-объект."})
        return data


class BaseSerializer:
    """Общие преобразования значений с накоплением ошибок."""

    @staticmethod
    def _as_text(value, field: str, errors: dict, *, max_length: int) -> str:
        if not isinstance(value, str):
            errors[field] = "Ожидалась строка."
            return ""
        text = value.strip()
        if not text:
            errors[field] = "Поле не может быть пустым."
        elif len(text) > max_length:
            errors[field] = f"Максимальная длина — {max_length} символов."
        return text

    @staticmethod
    def _as_int(
        value,
        field: str,
        errors: dict,
        *,
        minimum: int | None = None,
        maximum: int | None = None,
    ) -> int:
        if isinstance(value, bool):
            errors[field] = "Ожидалось целое число."
            return 0
        try:
            number = int(value)
        except (TypeError, ValueError):
            errors[field] = "Ожидалось целое число."
            return 0
        if isinstance(value, float) and not value.is_integer():
            errors[field] = "Ожидалось целое число."
        elif minimum is not None and number < minimum:
            errors[field] = f"Минимальное значение — {minimum}."
        elif maximum is not None and number > maximum:
            errors[field] = f"Максимальное значение — {maximum}."
        return number

    @staticmethod
    def _as_decimal(
        value,
        field: str,
        errors: dict,
        *,
        minimum: Decimal | None = None,
        maximum: Decimal | None = None,
    ) -> Decimal:
        try:
            number = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            errors[field] = "Ожидалось число."
            return Decimal("0")
        if not number.is_finite():
            errors[field] = "Ожидалось конечное число."
        elif minimum is not None and number < minimum:
            errors[field] = f"Минимальное значение — {minimum}."
        elif maximum is not None and number > maximum:
            errors[field] = f"Максимальное значение — {maximum}."
        return number

    @staticmethod
    def _as_date(value, field: str, errors: dict) -> date | None:
        if isinstance(value, date):
            return value
        try:
            return date.fromisoformat(str(value))
        except (TypeError, ValueError):
            errors[field] = "Ожидалась дата в формате ГГГГ-ММ-ДД."
            return None

    @staticmethod
    def _as_surface(value, field: str, errors: dict) -> str:
        if not isinstance(value, str):
            errors[field] = "Ожидалась строка."
            return Route.Surface.ASPHALT.value
        normalized = value.strip()
        normalized = SURFACE_ALIASES.get(normalized.lower(), normalized)
        if normalized not in SURFACE_VALUES:
            errors[field] = (
                "Допустимые значения: "
                + ", ".join(sorted(SURFACE_VALUES))
                + " (или asphalt, gravel, ground, other)."
            )
        return normalized

    @staticmethod
    def _as_status(value, field: str, errors: dict) -> str:
        if not isinstance(value, str):
            errors[field] = "Ожидалась строка."
            return Ride.Status.ACTIVE.value
        normalized = value.strip()
        if normalized not in Ride.Status.values:
            errors[field] = (
                "Допустимые значения: "
                + ", ".join(Ride.Status.values)
                + "."
            )
        return normalized

    @staticmethod
    def _check_object(data) -> None:
        if not isinstance(data, dict):
            raise ValidationFailure({"body": "Ожидался JSON-объект."})


class RouteSerializer(BaseSerializer):
    """Валидация тела запроса для создания/изменения маршрута."""

    @classmethod
    def parse(cls, data, *, partial: bool = False) -> dict:
        cls._check_object(data)
        errors: dict[str, str] = {}
        payload: dict = {}

        if "title" in data:
            payload["title"] = cls._as_text(
                data.get("title"), "title", errors, max_length=120
            )
        elif not partial:
            errors["title"] = "Обязательное поле."

        if "distance_km" in data:
            payload["distance_km"] = cls._as_decimal(
                data.get("distance_km"),
                "distance_km",
                errors,
                minimum=Decimal("0.01"),
                maximum=Decimal("99999.99"),
            )
        elif not partial:
            errors["distance_km"] = "Обязательное поле."

        if "elevation_gain_m" in data:
            payload["elevation_gain_m"] = cls._as_int(
                data.get("elevation_gain_m"),
                "elevation_gain_m",
                errors,
                minimum=0,
                maximum=100000,
            )
        elif not partial:
            payload["elevation_gain_m"] = 0

        if "surface" in data:
            payload["surface"] = cls._as_surface(
                data.get("surface"), "surface", errors
            )
        elif not partial:
            payload["surface"] = Route.Surface.ASPHALT.value

        if errors:
            raise ValidationFailure(errors)
        return payload


class RideSerializer(BaseSerializer):
    """Валидация тела запроса для поездки.

    Поля ``avg_hr`` и ``max_hr`` необязательны, но если переданы — должны
    передаваться вместе: по ним сразу рассчитывается результат.
    """

    @classmethod
    def parse(cls, data, *, partial: bool = False) -> dict:
        cls._check_object(data)
        errors: dict[str, str] = {}
        payload: dict = {}

        if "route_id" in data:
            payload["route_id"] = cls._as_int(
                data.get("route_id"), "route_id", errors, minimum=1
            )
        elif not partial:
            errors["route_id"] = "Обязательное поле."

        if "rider" in data:
            payload["rider"] = cls._as_text(
                data.get("rider"), "rider", errors, max_length=80
            )
        elif not partial:
            errors["rider"] = "Обязательное поле."

        if "date" in data:
            payload["date"] = cls._as_date(data.get("date"), "date", errors)
        elif not partial:
            errors["date"] = "Обязательное поле."

        if "duration_min" in data:
            payload["duration_min"] = cls._as_int(
                data.get("duration_min"),
                "duration_min",
                errors,
                minimum=1,
                maximum=10000,
            )
        elif not partial:
            errors["duration_min"] = "Обязательное поле."

        if "status" in data:
            payload["status"] = cls._as_status(
                data.get("status"), "status", errors
            )
        elif not partial:
            payload["status"] = Ride.Status.ACTIVE.value

        has_avg_hr = "avg_hr" in data
        has_max_hr = "max_hr" in data
        if has_avg_hr != has_max_hr:
            message = "Поля avg_hr и max_hr нужно передавать вместе."
            errors["avg_hr" if not has_avg_hr else "max_hr"] = message
        if has_avg_hr and has_max_hr:
            avg_hr = cls._as_int(
                data.get("avg_hr"), "avg_hr", errors, minimum=30, maximum=250
            )
            max_hr = cls._as_int(
                data.get("max_hr"), "max_hr", errors, minimum=30, maximum=250
            )
            if not errors.get("avg_hr") and not errors.get("max_hr"):
                if avg_hr > max_hr:
                    errors["avg_hr"] = (
                        "Средний пульс не может быть выше максимального."
                    )
                else:
                    payload["avg_hr"] = avg_hr
                    payload["max_hr"] = max_hr

        if errors:
            raise ValidationFailure(errors)
        return payload


class ResultSerializer(BaseSerializer):
    """Валидация тела запроса для результата."""

    @classmethod
    def parse(cls, data, *, partial: bool = False) -> dict:
        cls._check_object(data)
        errors: dict[str, str] = {}
        payload: dict = {}

        if "ride_id" in data:
            payload["ride_id"] = cls._as_int(
                data.get("ride_id"), "ride_id", errors, minimum=1
            )
        elif not partial:
            errors["ride_id"] = "Обязательное поле."

        for field in ("avg_hr", "max_hr"):
            if field in data:
                payload[field] = cls._as_int(
                    data.get(field),
                    field,
                    errors,
                    minimum=30,
                    maximum=250,
                )
            elif not partial:
                errors[field] = "Обязательное поле."

        if (
            "avg_hr" in payload
            and "max_hr" in payload
            and "avg_hr" not in errors
            and "max_hr" not in errors
            and payload["avg_hr"] > payload["max_hr"]
        ):
            errors["avg_hr"] = (
                "Средний пульс не может быть выше максимального."
            )

        if errors:
            raise ValidationFailure(errors)
        return payload


class PaginationSerializer(BaseSerializer):
    """Разбор limit/offset с ограничениями."""

    @classmethod
    def parse(cls, request) -> tuple[int, int]:
        errors: dict[str, str] = {}
        limit = cls._as_int(
            request.GET.get("limit", 20),
            "limit",
            errors,
            minimum=1,
            maximum=100,
        )
        offset = cls._as_int(
            request.GET.get("offset", 0), "offset", errors, minimum=0
        )
        if errors:
            raise ValidationFailure(errors)
        return limit, offset


class OrderingSerializer(BaseSerializer):
    """Проверка параметра ordering по белому списку."""

    @classmethod
    def parse(cls, request, allowed: set[str], default: str) -> str:
        raw = request.GET.get("ordering", default).strip()
        field = raw[1:] if raw.startswith("-") else raw
        if field not in allowed:
            raise ValidationFailure({
                "ordering": (
                    "Допустимые поля: "
                    + ", ".join(sorted(allowed))
                    + "; перед именем поля можно поставить минус."
                )
            })
        return raw
