from typing import Any


def calculate_average_speed(
    distance_km: float, duration_minutes: int
) -> float:
    if duration_minutes <= 0:
        return 0.0
    return round(distance_km / (duration_minutes / 60.0), 2)


def determine_heart_rate_zone(avg_heart_rate: int, max_heart_rate: int) -> str:
    if max_heart_rate <= 0:
        return "Некорректный пульс"

    hr_percentage = (avg_heart_rate / max_heart_rate) * 100.0

    if hr_percentage < 60.0:
        return "Восстановительная (Зона 1: < 60%)"
    elif hr_percentage < 70.0:
        return "Аэробная (Зона 2: 60-70%)"
    elif hr_percentage < 80.0:
        return "Темповая (Зона 3: 70-80%)"
    elif hr_percentage < 90.0:
        return "Анаэробная (Зона 4: 80-90%)"
    return "Максимальная (Зона 5: > 90%)"


def calculate_calories(duration_min: int, avg_hr: int) -> int:
    return int(duration_min * avg_hr * 0.07)


def add_result(
    results: list[dict[str, Any]],
    ride_id: int,
    distance_km: float,
    duration_min: int,
    avg_hr: int,
    max_hr: int
) -> dict[str, Any]:
    new_id = 1 if not results else max(r["id"] for r in results) + 1
    avg_spd = calculate_average_speed(distance_km, duration_min)
    zone = determine_heart_rate_zone(avg_hr, max_hr)
    cals = calculate_calories(duration_min, avg_hr)

    result = {
        "id": new_id,
        "ride_id": ride_id,
        "avg_speed_kmh": avg_spd,
        "avg_hr": avg_hr,
        "max_hr": max_hr,
        "hr_zone": zone,
        "calories": cals
    }
    results.append(result)
    return result


def get_result_by_ride_id(
    results: list[dict[str, Any]], ride_id: int
) -> dict[str, Any] | None:
    for res in results:
        if res.get("ride_id") == ride_id:
            return res
    return None


def get_best_speed_result(
    results: list[dict[str, Any]]
) -> dict[str, Any] | None:
    if not results:
        return None
    return max(results, key=lambda r: r.get("avg_speed_kmh", 0.0))
