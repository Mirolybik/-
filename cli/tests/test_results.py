from results import (
    add_result,
    calculate_average_speed,
    determine_heart_rate_zone,
    get_best_speed_result,
)


def test_calculate_average_speed():
    assert calculate_average_speed(30.0, 60) == 30.0
    assert calculate_average_speed(15.0, 0) == 0.0


def test_determine_heart_rate_zone():
    zone = determine_heart_rate_zone(170, 200)
    assert "Анаэробная" in zone


def test_add_and_best_result():
    results = []
    r1 = add_result(results, 1, 20.0, 60, 140, 170)
    r2 = add_result(results, 2, 40.0, 60, 155, 180)

    assert len(results) == 2
    assert r1["avg_speed_kmh"] == 20.0
    assert r2["avg_speed_kmh"] == 40.0

    best = get_best_speed_result(results)
    assert best is not None
    assert best["id"] == r2["id"]
