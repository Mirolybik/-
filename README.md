# VeloTrack — система мониторинга велопоездок

Учебный проект: веб-приложение на Django для учёта маршрутов, поездок и
телеметрии пульса, REST API и отдельная CLI-версия в каталоге `cli/`.

Канонический источник данных — база Django ORM (SQLite локально,
PostgreSQL в production). JSON-файлы сохранены для CLI и обмена данными:
`import_json` загружает их в БД, `export_json` выгружает изменения обратно.

Архитектура построена на классах: страницы сайта — Django class-based views,
эндпоинты API — наследники `APIView`, бизнес-логика — сервисные классы,
валидация — классы-сериализаторы, аутентификация и лимитирование —
`BasicAuthenticator` и `RateLimiter`.

## Возможности

- учёт маршрутов (дистанция, набор высоты, тип покрытия);
- регистрация поездок и расчёт результата (средняя скорость, пульсовая зона,
  калории);
- сортировка маршрутов по дистанции, фильтрация по набору высоты;
- определение рекорда средней скорости;
- веб-интерфейс на Django-шаблонах;
- REST API с фильтрами, пагинацией, валидацией и Basic-аутентификацией;
- админка Django и вход пользователей;
- production-конфигурация: Docker, Gunicorn, Nginx, healthcheck.

## Структура проекта

```
.
├── cli/                     # автономная консольная версия
│   ├── main.py              # интерактивное меню
│   ├── storage.py           # загрузка/сохранение JSON
│   ├── routes.py            # операции над маршрутами
│   ├── rides.py             # операции над поездками
│   ├── results.py           # расчёты и операции над результатами
│   ├── utils.py             # ввод с валидацией
│   ├── data/                # JSON-данные CLI и обмена
│   ├── tests/               # pytest-тесты CLI
│   ├── requirements.txt     # отдельные зависимости CLI
│   ├── setup.sh             # создание cli/.venv
│   ├── run.sh               # запуск CLI
│   └── README.md            # документация CLI
├── manage.py
├── velotrack_project/       # настройки Django, корневые URL
├── velotrack/
│   ├── models.py            # Route, Ride, Result
│   ├── calculations.py      # RideCalculator
│   ├── services.py          # ResultService, RideService, DashboardService
│   ├── views.py             # class-based views сайта и healthcheck
│   ├── admin.py             # админка
│   ├── api/                 # REST API v1
│   │   ├── auth.py          # BasicAuthenticator (HTTP Basic)
│   │   ├── throttle.py      # RateLimiter
│   │   ├── serializers.py   # классы валидации JSON
│   │   ├── utils.py         # QueryParams, ModelLookup, RecordPermissions
│   │   ├── http.py          # APIResponse
│   │   ├── views.py         # классы эндпоинтов
│   │   ├── schema.py        # OpenAPI 3.0
│   │   └── urls.py
│   ├── management/commands/ # import_json, export_json
│   ├── migrations/          # схема БД + импорт JSON
│   ├── templates/
│   └── static/
├── deploy/                  # Gunicorn, Nginx, systemd
├── Dockerfile
└── docker-compose.yml
```

## Модель данных

- `Route` — `title`, `distance_km`, `elevation_gain_m`, `surface`;
- `Ride` — `route` (FK, PROTECT), `rider`, `date`, `duration_min`, `created_by`;
- `Result` — `ride` (OneToOne, CASCADE), `avg_speed_kmh`, `avg_hr`, `max_hr`,
  `hr_zone`, `calories`.

Схема нормализована до 3НФ. В БД заданы индексы по дистанции, набору высоты,
покрытию, дате, райдеру, скорости и пульсовой зоне, а также CHECK-ограничения
на положительную дистанцию, длительность и корректность пульса.

## Запуск

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python manage.py migrate
python manage.py import_json --if-empty   # перенести cli/data/*.json в БД
python manage.py createsuperuser          # для админки и API
python manage.py runserver
# http://127.0.0.1:8000/
```

Скрипт `run.sh` запускает dev-сервер на порту 8001:

```bash
./run.sh
./run.sh 8080
PORT=8080 ./run.sh
```

### CLI-версия

CLI вынесена в отдельный каталог со своим окружением, данными и
документацией — см. [`cli/README.md`](cli/README.md).

```bash
cd cli
./setup.sh     # один раз: создать cli/.venv
./run.sh       # запустить CLI
```

После изменений в CLI перенесите данные в БД:

```bash
python manage.py import_json --clear
```

Обратная выгрузка изменений сайта/API в JSON для CLI:

```bash
python manage.py export_json
```

## Веб-страницы

| Страница | URL | Имя маршрута |
|---|---|---|
| Главная | `/` | `velotrack:index` |
| Маршруты | `/routes/` | `velotrack:routes` |
| Карточка маршрута | `/routes/<id>/` | `velotrack:route_detail` |
| Поездки и телеметрия | `/rides/` | `velotrack:rides` |
| Рекорд скорости | `/best/` | `velotrack:best` |
| Вход | `/accounts/login/` | `login` |
| Админка | `/admin/` | — |
| Healthcheck | `/health/` | `health` |
| REST API | `/api/v1/` | `api:index` |
| Документация API | `/api/v1/docs/` | `api:docs` |
| OpenAPI-схема | `/api/v1/schema/` | `api:schema` |

## REST API

Базовый адрес — `/api/v1/`. Чтение доступно без авторизации, изменение —
по HTTP Basic. Удаление маршрутов — только staff-пользователю.

| Ресурс | Методы | URL |
|---|---|---|
| Маршруты | GET, POST | `/api/v1/routes/` |
| Маршрут | GET, PUT, PATCH, DELETE | `/api/v1/routes/<id>/` |
| Поездки | GET, POST | `/api/v1/rides/` |
| Поездка | GET, PUT, PATCH, DELETE | `/api/v1/rides/<id>/` |
| Результаты | GET, POST | `/api/v1/results/` |
| Результат | GET, PUT, PATCH, DELETE | `/api/v1/results/<id>/` |
| Рекорд | GET | `/api/v1/best/` |
| Healthcheck | GET | `/api/v1/health/` |

Примеры:

```bash
curl http://127.0.0.1:8000/api/v1/routes/

curl -u admin:password -X POST http://127.0.0.1:8000/api/v1/rides/ \
  -H "Content-Type: application/json" \
  -d '{"route_id": 1, "rider": "Иван М.", "date": "2026-09-20",
       "duration_min": 45, "avg_hr": 155, "max_hr": 180}'
```

Особенности API:

- единый формат ошибок `{"error": {"code", "message", "details"}}`;
- пагинация `limit` (до 100) и `offset`;
- фильтры и `ordering` по белому списку;
- расчёт результата при создании поездки, если переданы `avg_hr` и `max_hr`;
- пересчёт результата при изменении маршрута, длительности или пульса;
- запрет удаления маршрута с поездками (409);
- ограничение частоты запросов (по умолчанию 120 запросов в минуту);
- OpenAPI 3.0 по адресу `/api/v1/schema/`.

## Тесты

```bash
python manage.py test velotrack # сайт, API, миграции, команды
flake8                          # стиль Django-кода и CLI

cd cli
.venv/bin/pytest -q             # бизнес-логика CLI
```

## Деплой

Production-стек: PostgreSQL, Gunicorn, Nginx.

```bash
cp .env.example .env
# задайте DJANGO_SECRET_KEY, POSTGRES_PASSWORD, DJANGO_ALLOWED_HOSTS
docker compose up -d --build
# http://127.0.0.1:8080/
```

Контейнер `web` при старте применяет миграции, собирает статику и при
`IMPORT_JSON_ON_START=1` импортирует JSON в пустую БД. Nginx раздаёт статику,
проксирует приложение и проверяет `/health/`.

Для деплоя без Docker есть:

- `deploy/gunicorn.conf.py` — настройки Gunicorn;
- `deploy/nginx/velotrack.conf` — reverse proxy;
- `deploy/systemd/velotrack.service` — unit-файл systemd.

В production задайте `DJANGO_DEBUG=0`, `DJANGO_SECURE_COOKIES=1`,
`DJANGO_SECURE_SSL_REDIRECT=1` и `DJANGO_SECURE_HSTS_SECONDS` после настройки
HTTPS. Basic-аутентификация API должна использоваться только по HTTPS.
