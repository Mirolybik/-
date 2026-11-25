"""Вспомогательные функции VeloTrack."""

from django.utils.text import slugify

# Простая транслитерация для slug: URL должен оставаться ASCII.
_TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e",
    "ё": "e", "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k",
    "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
    "с": "s", "т": "t", "у": "u", "ф": "f", "х": "h", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "sch", "ъ": "", "ы": "y", "ь": "",
    "э": "e", "ю": "yu", "я": "ya",
}


def translit_slug(value: str, max_length: int = 160) -> str:
    """Строит ASCII-slug из русского или латинского текста."""
    prepared = "".join(_TRANSLIT.get(char, char) for char in value.lower())
    return slugify(prepared, allow_unicode=False)[:max_length].strip("-")
