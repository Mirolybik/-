from datetime import datetime


def input_int(prompt: str, min_val: int = 0) -> int:
    while True:
        try:
            value = int(input(prompt).strip())
            if value < min_val:
                print(f"Значение должно быть не меньше {min_val}.")
                continue
            return value
        except ValueError:
            print("Ошибка: введите целое число.")


def input_float(prompt: str, min_val: float = 0.0) -> float:
    while True:
        try:
            raw = input(prompt).strip().replace(",", ".")
            value = float(raw)
            if value < min_val:
                print(f"Значение должно быть не меньше {min_val}.")
                continue
            return value
        except ValueError:
            print("Ошибка: введите число.")


def input_date_iso(prompt: str) -> str:
    while True:
        raw_date = input(prompt).strip()
        try:
            parsed = datetime.strptime(raw_date, "%Y-%m-%d")  # noqa: DTZ007
            return parsed.strftime("%Y-%m-%d")
        except ValueError:
            print("Ошибка: формат даты должен быть ГГГГ-ММ-ДД.")
