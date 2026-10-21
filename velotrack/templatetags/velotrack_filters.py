from datetime import datetime

from django import template

register = template.Library()

MONTHS_RU = (
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
)

SURFACE_SLUGS = {
    "Асфальт": "asphalt",
    "Гравий": "gravel",
    "Грунт": "ground",
}


@register.filter
def ru_date(value):
    """Форматирует дату ГГГГ-ММ-ДД в вид «15 сентября 2026 г.»."""
    try:
        parsed = datetime.strptime(str(value), "%Y-%m-%d")
    except ValueError:
        return value
    return f"{parsed.day} {MONTHS_RU[parsed.month - 1]} {parsed.year} г."


@register.filter
def format_speed(value):
    """Выводит число с двумя знаками после запятой."""
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return "—"


@register.filter
def surface_slug(value):
    """Возвращает CSS-суффикс для типа покрытия (asphalt/gravel/ground)."""
    return SURFACE_SLUGS.get(str(value), "other")
