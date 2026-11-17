"""Расчётные формулы VeloTrack, используемые веб-частью и API."""


class RideCalculator:
    """Скорость, пульсовая зона и расход энергии."""

    @staticmethod
    def average_speed(distance_km: float, duration_minutes: int) -> float:
        if duration_minutes <= 0:
            return 0.0
        return round(distance_km / (duration_minutes / 60.0), 2)

    @staticmethod
    def heart_rate_zone(avg_heart_rate: int, max_heart_rate: int) -> str:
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

    @staticmethod
    def calories(duration_min: int, avg_hr: int) -> int:
        return int(duration_min * avg_hr * 0.07)
