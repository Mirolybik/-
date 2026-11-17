from pathlib import Path

from results import (
    add_result,
    get_best_speed_result,
    get_result_by_ride_id,
)
from rides import (
    add_ride,
    cancel_ride,
    get_ride_by_id,
)
from routes import (
    add_route,
    filter_routes_by_elevation,
    get_route_by_id,
    sort_routes_by_distance,
)
from storage import load_data, save_data
from utils import input_date_iso, input_float, input_int

BASE_DIR = Path(__file__).resolve().parent
ROUTES_FILE = str(BASE_DIR / "data" / "routes.json")
RIDES_FILE = str(BASE_DIR / "data" / "rides.json")
RESULTS_FILE = str(BASE_DIR / "data" / "results.json")


def show_routes(routes: list) -> None:
    if not routes:
        print("\nМаршруты отсутствуют.")
        return
    print("\n" + "=" * 70)
    print(f"{'ID':<4} | {'Название':<32} | {'Км':<6} | {'Набор':<6} | {'Покрытие'}")
    print("-" * 70)
    for r in routes:
        print(
            f"{r['id']:<4} | {r['title'][:32]:<32} | "
            f"{r['distance_km']:<6.1f} | {r['elevation_gain_m']:<6} | {r['surface']}"
        )
    print("=" * 70)


def show_rides_and_results(rides: list, routes: list, results: list) -> None:
    if not rides:
        print("\nПоездки отсутствуют.")
        return
    print("\n" + "=" * 88)
    print(
        f"{'ID':<4} | {'Дата':<10} | {'Райдер':<12} | "
        f"{'Маршрут':<22} | {'Мин':<5} | {'Ср. км/ч':<8} | {'Ккал'}"
    )
    print("-" * 88)
    for ride in rides:
        route = get_route_by_id(routes, ride["route_id"])
        route_title = route["title"] if route else "Неизвестный"
        res = get_result_by_ride_id(results, ride["id"])
        spd = f"{res['avg_speed_kmh']:.2f}" if res else "-"
        cals = f"{res['calories']}" if res else "-"
        print(
            f"{ride['id']:<4} | {ride['date']:<10} | {ride['rider'][:12]:<12} | "
            f"{route_title[:22]:<22} | {ride['duration_min']:<5} | "
            f"{spd:<8} | {cals}"
        )
    print("=" * 88)


def main() -> None:
    routes = load_data(ROUTES_FILE)
    rides = load_data(RIDES_FILE)
    results = load_data(RESULTS_FILE)

    while True:
        print("\n=== VeloTrack — Управление заездами ===")
        print("1. Показать список маршрутов")
        print("2. Добавить новый маршрут")
        print("3. Показать заезды и результаты телеметрии")
        print("4. Зарегистрировать поездку и рассчитать результат")
        print("5. Отменить (удалить) поездку")
        print("6. Сортировка маршрутов по дистанции")
        print("7. Поиск маршрутов с набором высоты")
        print("8. Показать рекорд скорости среди результатов")
        print("0. Выход и сохранение")

        choice = input("\nВыберите действие: ").strip()

        if choice == "1":
            show_routes(routes)

        elif choice == "2":
            title = input("Название маршрута: ").strip() or "Новый маршрут"
            dist = input_float("Дистанция (км): ", 0.1)
            elev = input_int("Набор высоты (м): ", 0)
            surf = input("Тип покрытия (Асфальт/Гравий/Грунт): ").strip() or "Асфальт"
            new_route = add_route(routes, title, dist, elev, surf)
            print(f"Маршрут добавлен с ID {new_route['id']}")

        elif choice == "3":
            show_rides_and_results(rides, routes, results)

        elif choice == "4":
            if not routes:
                print("Сначала добавьте хотя бы один маршрут.")
                continue
            show_routes(routes)
            route_id = input_int("Введите ID маршрута: ", 1)
            route = get_route_by_id(routes, route_id)
            if not route:
                print("Маршрут с таким ID не найден.")
                continue

            rider = input("Имя райдера: ").strip() or "Аноним"
            ride_date = input_date_iso("Дата (ГГГГ-ММ-ДД): ")
            duration = input_int("Длительность (мин): ", 1)
            avg_hr = input_int("Средний пульс: ", 40)
            max_hr = input_int("Максимальный пульс: ", avg_hr)

            new_ride = add_ride(rides, route_id, ride_date, duration, rider)
            res = add_result(
                results,
                new_ride["id"],
                route["distance_km"],
                duration,
                avg_hr,
                max_hr
            )

            print(f"\nПоездка зарегистрирована с ID {new_ride['id']}")
            print(f"Средняя скорость: {res['avg_speed_kmh']} км/ч")
            print(f"Пульсовая зона: {res['hr_zone']}")
            print(f"Затрачено энергии: {res['calories']} ккал")

        elif choice == "5":
            ride_id = input_int("Введите ID поездки для удаления: ", 1)
            if cancel_ride(rides, ride_id):
                res = get_result_by_ride_id(results, ride_id)
                if res:
                    results.remove(res)
                print("Поездка и связанный результат удалены.")
            else:
                print("Поездка с таким ID не найдена.")

        elif choice == "6":
            sorted_routes = sort_routes_by_distance(routes)
            print("\nМаршруты, отсортированные по возрастанию дистанции:")
            show_routes(sorted_routes)

        elif choice == "7":
            min_el = input_int("Минимальный набор высоты (м): ", 0)
            elev_routes = list(filter_routes_by_elevation(routes, min_el))
            print(f"\nНайдено маршрутов: {len(elev_routes)}")
            show_routes(elev_routes)

        elif choice == "8":
            best = get_best_speed_result(results)
            if best:
                ride = get_ride_by_id(rides, best["ride_id"])
                rider_name = ride["rider"] if ride else "Неизвестный"
                print(f"\nЛучшая средняя скорость: {best['avg_speed_kmh']} км/ч")
                print(f"Райдер: {rider_name}, результат ID: {best['id']}")
            else:
                print("\nНет данных о результатах.")

        elif choice == "0":
            save_data(ROUTES_FILE, routes)
            save_data(RIDES_FILE, rides)
            save_data(RESULTS_FILE, results)
            print("\nДанные сохранены. Завершение работы.")
            print(
                "Для веб-версии из корня проекта выполните: "
                "python manage.py import_json --clear"
            )
            break

        else:
            print("Неверный пункт меню.")


if __name__ == "__main__":
    main()
