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

- учёт маршрутов (дистанция, набор высоты, тип покрытия, slug);
- регистрация поездок со статусами `active` / `cancelled` / `completed`
  и расчёт результата (средняя скорость, пульсовая зона, калории);
- фильтрация, поиск, сортировка и пагинация списков маршрутов и поездок;
- определение свободных маршрутов на выбранную дату;
- определение рекорда средней скорости;
- веб-интерфейс на Django-шаблонах и контекстный процессор общих данных;
- пользовательская модель `users.User` на основе `AbstractUser`, регистрация,
  вход/выход, профиль, смена и восстановление пароля;
- разграничение доступа: личные поездки владельца и роль «Менеджер поездок»;
- файловый почтовый backend: письма для сброса пароля сохраняются в
  `sent_emails/`;
- REST API с фильтрами, пагинацией, валидацией и Basic-аутентификацией;
- настроенная админка Django: inline-связи, фильтры, поиск, массовые действия;
- Django Debug Toolbar в режиме разработки;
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
├── conftest.py              # общие pytest-фикстуры пользователей, маршрута, поездок
├── pytest.ini               # настройки pytest и pytest-django
├── templates/               # проектные шаблоны регистрации и паролей
├── velotrack_project/       # настройки Django, корневые URL
├── users/
│   ├── models.py            # User(AbstractUser) с полем name
│   ├── forms.py             # регистрация, вход, профиль
│   ├── views.py             # регистрация и профиль
│   ├── urls.py              # вход, выход, пароли, регистрация
│   ├── admin.py             # CustomUserAdmin и inline поездок
│   ├── context_processors.py# признак is_manager для шаблонов
│   └── tests/               # тесты моделей, форм, маршрутов и представлений users
├── velotrack/
│   ├── models.py            # Route, Ride, Result, статусы и QuerySet-менеджеры
│   ├── calculations.py      # RideCalculator
│   ├── services.py          # ResultService, RideService, DashboardService
│   ├── forms.py             # RideForm с проверкой занятости маршрута
│   ├── context_processors.py# общие данные для всех шаблонов
│   ├── utils.py             # транслитерация slug
│   ├── debug.py             # условие показа Debug Toolbar
│   ├── views.py             # class-based views сайта и healthcheck
│   ├── admin.py             # настроенная админка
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
│   ├── tests/               # тесты моделей, менеджеров, форм, URL и представлений
│   ├── templates/
│   └── static/
├── deploy/                  # Gunicorn, Nginx, systemd
├── Dockerfile
└── docker-compose.yml
```

## Модель данных

- `Route` — `title`, `slug`, `distance_km`, `elevation_gain_m`, `surface`,
  вычисляемое поле `is_long` (`GeneratedField`, `distance_km >= 20`);
- `Ride` — `route` (FK, PROTECT), `rider`, `date`, `duration_min`,
  `status` (`RideStatus`), `created_by`;
- `Result` — `ride` (OneToOne, CASCADE), `avg_speed_kmh`, `avg_hr`, `max_hr`,
  `hr_zone`, `calories`.

Схема нормализована до 3НФ. В БД заданы индексы по дистанции, набору высоты,
покрытию, дате, райдеру, статусу, скорости и пульсовой зоне, а также
CHECK-ограничения на положительную дистанцию, длительность и корректность
пульса.

`Route.slug` формируется автоматически из названия с транслитерацией
(`velotrack/utils.py`) и обеспечивает человекочитаемый URL карточки.

## Django ORM (практика №9)

Все операции с данными выполняются через Django ORM, без SQL-строк в
представлениях. Основные приёмы:

| Операция | Где используется |
|---|---|
| `filter()` по одному полю | `/routes/?surface=...` — `RouteListView` |
| `filter()` по нескольким условиям | `/routes/?min_distance=&max_distance=` |
| `filter()` по связанному полю | `/rides/?min_speed=` — `result__avg_speed_kmh__gte` |
| `exclude()` | `/routes/?without_rides=1` — маршруты без поездок |
| `Q()` и поиск | поиск по райдеру и названию маршрута в API |
| `order_by()` по белому списку | параметр `ordering` на страницах и в API |
| `select_related()` | поездки с маршрутом, результатом и автором |
| `values()` | экспорт JSON в `export_json` |
| `values()` + `annotate()` + `F()` | экспорт поездок с названием маршрута |
| `aggregate()` | счётчики главной страницы, лучшая скорость |
| `annotate()` + `Count`/`Avg`/`F` | поездки и средняя скорость маршрута, м/км |
| `Paginator` / `paginate_by` | списки маршрутов и поездок |
| `get_object_or_404()` | карточка маршрута и другие страницы |

Примеры:

```python
from django.db.models import Avg, Count, F

# Фильтрация по связанной модели и сортировка.
Ride.objects.filter(result__avg_speed_kmh__gte=20).order_by("-date")

# Маршруты без поездок.
Route.objects.exclude(rides__isnull=False)

# Агрегация одним запросом.
Route.objects.aggregate(
    routes=Count("id", distinct=True),
    rides=Count("rides", distinct=True),
)

# Аннотация: число поездок и средняя скорость по маршруту.
Route.objects.annotate(
    rides_count=Count("rides", distinct=True),
    avg_speed=Avg("rides__result__avg_speed_kmh"),
    climb_per_km=F("elevation_gain_m") / F("distance_km"),
)

# Словари вместо объектов модели для экспорта.
Route.objects.values("id", "title", "distance_km", "surface")

# values() + annotate() + F(): название маршрута прямо в словаре.
Ride.objects.annotate(route_title=F("route__title")).values(
    "id", "route_id", "route_title", "date", "rider"
)
```

Пагинация настроена через `paginate_by`: 5 маршрутов и 10 поездок на
страницу. Шаблон `_pagination.html` использует `{% querystring %}`, поэтому
при переходе между страницами сохраняются активные фильтры, поиск и
сортировка. Некорректные значения фильтров не приводят к ошибке 500 —
пользователь видит сообщение и исходный список.

## Админка, статусы и расширения ORM (практика №10)

### Статусы поездок

`RideStatus` — `TextChoices` с тремя значениями:

| Значение | Подпись |
|---|---|
| `active` | Активна |
| `cancelled` | Отменена |
| `completed` | Завершена |

Статус используется в модели (`Ride.Status`), менеджере, представлениях,
админке, API, шаблонах и JSON-обмене. Сравнение выполняется с константами
`Ride.Status.*`, а не с произвольными строками.

### Менеджеры и QuerySet

`RideQuerySet`:

```python
Ride.objects.active()
Ride.objects.cancelled()
Ride.objects.completed()
Ride.objects.for_date(date(2026, 9, 15))
Ride.objects.with_results()
Ride.objects.without_results()
Ride.objects.fast(Decimal("20"))
```

`RouteQuerySet.available_on(day)` исключает маршруты, у которых есть активная
поездка на указанную дату. Те же методы используются в представлениях, API и
админке, поэтому условия не дублируются.

### Slug и `get_absolute_url()`

Канонический адрес карточки маршрута — `/routes/<slug>/`. Метод
`Route.get_absolute_url()` формирует его через `reverse()` и именованный
маршрут `velotrack:route_detail`. Старый адрес `/routes/<id>/` сохранён как
`velotrack:route_detail_by_id` для совместимости.

### Генерируемое поле

`Route.is_long` — `GeneratedField` с `db_persist=True`. Значение вычисляет
база данных по выражению `distance_km >= 20`; в Python его нельзя присвоить
вручную. После изменения дистанции и `save()` поле пересчитывается.

### Контекстный процессор

`velotrack.context_processors.velotrack_context` передаёт во все шаблоны
`site_name`, `site_tagline`, `routes_total`, `rides_total` и `status_choices`.
Он зарегистрирован в `TEMPLATES[...]["OPTIONS"]["context_processors"]`.

### Django Debug Toolbar

Панель подключается только при `DEBUG=True` и выключена во время тестов.
Настройки:

- `DEBUG_TOOLBAR_ENABLED` — вычисляется из `DEBUG` и `DJANGO_DEBUG_TOOLBAR`;
- `INTERNAL_IPS` — локальные адреса;
- `SHOW_TOOLBAR_CALLBACK` — `velotrack.debug.show_toolbar`;
- адрес панели — `/__debug__/`.

### Админка

- `RouteAdmin`: столбцы `slug`, `is_long`, число поездок; фильтры по покрытию
  и признаку длинного маршрута; поиск по названию и slug; inline поездок;
  редактирование набора высоты прямо в списке.
- `RideAdmin`: статус в списке и фильтре, inline результата, mass actions
  «Активна», «Отменена», «Завершена», `list_per_page`, `date_hierarchy`.
- `ResultAdmin`: сортировка по скорости, фильтр по пульсовой зоне, пересчёт
  результата при сохранении.
- `CustomUserAdmin` (`users/admin.py`): столбцы `name`, `email`, число групп,
  поиск по логину/имени/почте, inline созданных пользователем поездок,
  стандартные `fieldsets`/`add_fieldsets` с дополнительным полем `name`.

## Запуск

```bash
python3 -m venv .venv
source .venv/bin/activate        # bash / zsh
# source .venv/bin/activate.fish # fish
pip install -r requirements.txt

python manage.py migrate
python manage.py import_json --if-empty   # перенести cli/data/*.json в БД
python manage.py createsuperuser          # для админки и API
python manage.py runserver
# http://127.0.0.1:8000/
```

Если активация не сработала (например, в fish попытались выполнить
bash-скрипт `activate`), активировать окружение не обязательно: вызывайте
интерпретатор venv напрямую.

```bash
.venv/bin/python manage.py check
.venv/bin/python manage.py shell
.venv/bin/python manage.py runserver
.venv/bin/python -m pytest -q
```

`./run.sh` тоже использует `.venv/bin/python` напрямую, поэтому работает без
активации.

Если база создавалась до появления пользовательской модели (в ней была
стандартная таблица `auth_user`), переключение на `AUTH_USER_MODEL='users.User'`
требует пересоздания локальной БД. Сделайте резервную копию, затем:

```bash
cp db.sqlite3 db.sqlite3.backup
rm db.sqlite3
.venv/bin/python manage.py migrate
.venv/bin/python manage.py import_json --if-empty
.venv/bin/python manage.py createsuperuser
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
| Карточка маршрута | `/routes/<slug>/` | `velotrack:route_detail` |
| Карточка по id (совместимость) | `/routes/<id>/` | `velotrack:route_detail_by_id` |
| Поездки и телеметрия | `/rides/` | `velotrack:rides` |
| Мои поездки | `/my/rides/` | `velotrack:my_rides` |
| Создание поездки | `/rides/create/` | `velotrack:ride_create` |
| Карточка поездки | `/rides/<id>/` | `velotrack:ride_detail` |
| Редактирование поездки | `/rides/<id>/edit/` | `velotrack:ride_update` |
| Отмена поездки (POST) | `/rides/<id>/cancel/` | `velotrack:ride_cancel` |
| Рекорд скорости | `/best/` | `velotrack:best` |
| Вход | `/accounts/login/` | `users:login` |
| Выход (POST) | `/accounts/logout/` | `users:logout` |
| Регистрация | `/accounts/register/` | `users:register` |
| Регистрация завершена | `/accounts/register/done/` | `users:register_done` |
| Профиль | `/accounts/profile/` | `users:profile` |
| Смена пароля | `/accounts/password-change/` | `users:password_change` |
| Восстановление пароля | `/accounts/password-reset/` | `users:password_reset` |
| Админка | `/admin/` | — |
| Healthcheck | `/health/` | `health` |
| REST API | `/api/v1/` | `api:index` |
| Документация API | `/api/v1/docs/` | `api:docs` |
| OpenAPI-схема | `/api/v1/schema/` | `api:schema` |

Фильтры страницы маршрутов: `search`, `surface`, `min_distance`,
`max_distance`, `without_rides`, `available_on`, `ordering`, `page`.

Фильтры страницы поездок: `rider`, `route`, `date_from`, `date_to`, `status`,
`has_result`, `min_speed`, `ordering`, `page`.

## Пользователи и аутентификация

Учётные записи хранятся в пользовательской модели `users.User`, наследующей
`AbstractUser`. Дополнительное поле `name` используется для отображения имени;
`AUTH_USER_MODEL = 'users.User'` связывает модель с `Ride.created_by` и
административной панелью.

Основные настройки:

```python
AUTH_USER_MODEL = 'users.User'
LOGIN_URL = 'users:login'
LOGIN_REDIRECT_URL = 'velotrack:index'
LOGOUT_REDIRECT_URL = 'velotrack:index'
```

- регистрация — `CustomUserCreationForm` (`username`, `name`, `email`,
  пароль и подтверждение) и `CreateView`;
- вход и выход — встроенные `LoginView` / `LogoutView`;
- профиль — `UserProfileForm` с полями `name` и `email`; логин только
  отображается и не редактируется;
- пароли — встроенные `PasswordChangeView`, `PasswordResetView`,
  `PasswordResetConfirmView` и сопутствующие представления;
- письма для сброса пароля сохраняются файловым backend-ом в `sent_emails/`
  (каталог добавлен в `.gitignore`).

Разграничение доступа:

- `/rides/` остаётся публичной витриной поездок и телеметрии, а
  `/my/rides/` требует входа и показывает только записи `created_by=user`;
- создание, редактирование, просмотр карточки и отмена поездки требуют
  авторизации; чужая поездка не попадает в queryset и даёт 404;
- владелец новой поездки назначается на сервере в `form_valid()`;
- участники группы «Менеджеры поездок» получают разрешения
  `view_ride`, `change_ride`, `cancel_ride` и могут работать с любыми
  поездками;
- главная страница, маршруты, рекорд и API сохраняют прежнюю доступность.

Для демонстрации доступа удобно создать двух пользователей и менеджера:

```bash
.venv/bin/python manage.py shell -c "
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
User = get_user_model()
for username, name, email in [
    ('demo1', 'Пользователь А', 'demo1@example.com'),
    ('demo2', 'Пользователь Б', 'demo2@example.com'),
    ('manager', 'Менеджер', 'manager@example.com'),
]:
    user, _ = User.objects.get_or_create(
        username=username,
        defaults={'name': name, 'email': email},
    )
    user.set_password('DemoPass123!')
    user.save()
User.objects.get(username='manager').groups.add(
    Group.objects.get(name='Менеджеры поездок')
)
print('Готово: demo1, demo2, manager / DemoPass123!')
"
```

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
- фильтры по связанным моделям: `surface` и `min_speed` у поездок,
  `route_id` у результатов;
- `without_rides=1` — только маршруты без поездок;
- `available_on=ГГГГ-ММ-ДД` — только маршруты без активных поездок на дату;
- `status=active|cancelled|completed` — фильтр поездок по статусу;
- в JSON маршрута возвращаются `slug`, `url`, `is_long`, в JSON поездки —
  `status` и `status_label`;
- расчёт результата при создании поездки, если переданы `avg_hr` и `max_hr`;
- пересчёт результата при изменении маршрута, длительности или пульса;
- запрет удаления маршрута с поездками (409);
- ограничение частоты запросов (по умолчанию 120 запросов в минуту);
- OpenAPI 3.0 по адресу `/api/v1/schema/`.

## Тесты

Автоматизированные тесты Django-проекта организованы по приложениям:
`velotrack/tests/` (модели, менеджеры, формы, URL, представления и доступ),
`users/tests/` (пользовательская модель, формы, регистрация, вход, профиль),
`cli/tests/` (бизнес-логика CLI). Общие фикстуры `user`, `another_user`,
`route`, `ride`, `cancelled_ride`, `completed_ride`, `another_users_ride` и
`authenticated_client` находятся в корневом `conftest.py`. Тесты используют
отдельную тестовую БД SQLite и не изменяют `db.sqlite3`.

```bash
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python -m pytest -v             # все тесты: Django + CLI
.venv/bin/python -m pytest users/tests/   # пользовательская подсистема
.venv/bin/python -m pytest velotrack/tests/test_forms.py
.venv/bin/python -m pytest -k "another_users"  # фильтр по имени теста
.venv/bin/python -m pytest --lf           # только упавшие в прошлом запуске
.venv/bin/python -m pytest -x             # остановиться на первой ошибке
.venv/bin/python -m pytest --collect-only # проверить обнаружение тестов
.venv/bin/python -m flake8 . --extend-exclude=.venv

# Django TestCase-тесты (legacy-набор) также запускаются штатным runner'ом:
.venv/bin/python manage.py test velotrack

cd cli
.venv/bin/python -m pytest -q             # только бизнес-логика CLI
```

На момент ПР15 полный запуск `pytest` собирает 225 тестов (включая 9 тестов
CLI) и завершается успешно; `flake8` замечаний не выдаёт.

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
