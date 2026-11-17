# VeloTrack CLI

Консольная версия VeloTrack для работы с маршрутами, поездками и
результатами телеметрии. Хранит данные в JSON и не зависит от Django.

## Возможности

- просмотр, добавление и сортировка маршрутов;
- поиск маршрутов по набору высоты;
- регистрация поездок с расчётом средней скорости, пульсовой зоны и калорий;
- отмена поездки вместе со связанным результатом;
- определение рекорда средней скорости;
- хранение данных в `data/routes.json`, `data/rides.json`, `data/results.json`.

## Структура

```
cli/
├── main.py          # интерактивное меню
├── routes.py        # операции над маршрутами
├── rides.py         # операции над поездками
├── results.py       # расчёты и операции над результатами
├── storage.py       # чтение/запись JSON
├── utils.py         # ввод с валидацией
├── data/            # JSON-данные CLI
├── tests/           # pytest-тесты
├── pytest.ini
├── requirements.txt
├── setup.sh         # создание отдельного окружения
└── run.sh           # запуск CLI
```

## Своё окружение

CLI использует только стандартную библиотеку Python. Отдельное окружение
нужно для тестов и линтера:

```bash
cd cli
./setup.sh
```

Скрипт создаёт `cli/.venv` и устанавливает `requirements.txt`. Дальше
запускайте CLI через `./run.sh` — он автоматически активирует это окружение.

Ручной вариант:

```bash
cd cli
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Запуск

```bash
cd cli
./run.sh
```

Или без отдельного окружения:

```bash
cd cli
python3 main.py
```

## Тесты

```bash
cd cli
.venv/bin/pytest -q
```

## Связь с Django-версией

Канонические данные веб-приложения хранятся в БД. JSON-файлы CLI служат
точкой обмена:

```bash
# из корня проекта: JSON CLI -> база Django
python manage.py import_json --clear

# из корня проекта: база Django -> JSON CLI
python manage.py export_json
```

Обе команды по умолчанию используют каталог `cli/data`.
