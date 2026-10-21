from rides import (
    add_ride,
    cancel_ride,
    filter_rides_by_rider,
    get_ride_by_id,
)


def test_add_and_get_ride():
    rides = []
    created = add_ride(rides, 1, "2026-09-20", 60, "Иван")
    assert len(rides) == 1
    assert created["id"] == 1

    fetched = get_ride_by_id(rides, 1)
    assert fetched is not None
    assert fetched["rider"] == "Иван"


def test_cancel_ride():
    rides = [{"id": 1, "rider": "Иван"}, {"id": 2, "rider": "Алексей"}]
    assert cancel_ride(rides, 1) is True
    assert len(rides) == 1
    assert cancel_ride(rides, 999) is False


def test_filter_rides_by_rider():
    rides = [
        {"id": 1, "rider": "Иван М."},
        {"id": 2, "rider": "Сергей К."},
    ]
    filtered = filter_rides_by_rider(rides, "иван")
    assert len(filtered) == 1
    assert filtered[0]["id"] == 1
