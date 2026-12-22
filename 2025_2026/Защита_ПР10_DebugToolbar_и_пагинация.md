# Защита ПР10 — Debug Toolbar и совместная работа фильтров, сортировки и пагинации

Отдельный файл-сценарий для двух вопросов из таблицы оценивания ПР10:

1. «Продемонстрируйте анализ запросов списка бронирований с использованием
   Django Debug Toolbar».
2. «Продемонстрируйте совместную работу фильтрации, сортировки и пагинации».

В Roomly список бронирований, в VeloTrack его аналог — список поездок
`/rides/`. Модель `Ride` связана с `Route` и `Result`, поэтому на ней хорошо
видны и пагинация, и JOIN-запросы, и N+1.

Все команды, URL и SQL в файле проверены на локальной базе VeloTrack.

---

## 0. Подготовка

```bash
cd "/home/mirolybik/Program/Unik/Система мониторинга велопоездок"
source .venv/bin/activate        # bash / zsh
# source .venv/bin/activate.fish # fish

python manage.py check
./run.sh                         # http://127.0.0.1:8001/
```

Если активация не сработала, запускайте через venv напрямую:

```bash
.venv/bin/python manage.py check
./run.sh
```

`run.sh` сам использует `.venv/bin/python`, поэтому активация для него не
нужна.

### Проверить, что Debug Toolbar включён

```bash
curl -s http://127.0.0.1:8001/rides/ | grep -c djdt
```

Ожидается число больше нуля. Панель подключается только при `DEBUG=True`.
Отключить её можно переменной `DJANGO_DEBUG_TOOLBAR=0`:

```bash
DJANGO_DEBUG_TOOLBAR=0 ./run.sh
```

Настройки панели находятся в `velotrack_project/settings.py`:

```python
DEBUG_TOOLBAR_ENABLED = DEBUG and env_bool("DJANGO_DEBUG_TOOLBAR", True)
if DEBUG_TOOLBAR_ENABLED:
    INSTALLED_APPS.append("debug_toolbar")
    MIDDLEWARE.insert(1, "debug_toolbar.middleware.DebugToolbarMiddleware")
    INTERNAL_IPS = env_list("DJANGO_INTERNAL_IPS", "127.0.0.1,localhost")
    DEBUG_TOOLBAR_CONFIG = {
        "SHOW_TOOLBAR_CALLBACK": "velotrack.debug.show_toolbar",
    }
```

`show_toolbar()` возвращает `False`, если `DEBUG=False` или адрес клиента не
входит в `INTERNAL_IPS`. Поэтому в тестах панель не появляется и не влияет на
количество запросов.

### Подготовить данные для пагинации

В текущей базе всего 2 поездки, поэтому вторая страница не появится:
`_pagination.html` выводит навигацию только при `num_pages > 1`.

Создайте 12 временных поездок в Django Shell:

```bash
.venv/bin/python manage.py shell
```

```python
from datetime import date, timedelta

from velotrack.models import Ride, Route

route = Route.objects.get(pk=1)
for index in range(12):
    Ride.objects.create(
        route=route,
        rider=f"Демо {index + 1}",
        date=date(2026, 11, 1) + timedelta(days=index),
        duration_min=30,
        status=Ride.Status.ACTIVE,
    )

Ride.objects.filter(rider__startswith="Демо ").count()   # 12
```

Даты получаются с `2026-11-01` по `2026-11-12`. Все поездки привязаны к
маршруту 1, поэтому их легко отфильтровать по райдеру или дате.

После демонстрации удалите только временные записи:

```python
Ride.objects.filter(rider__startswith="Демо ").delete()
```

> Не удаляйте записи без фильтра по префиксу `Демо `: в базе есть реальные
> поездки «Иван М.».

---

## 1. Анализ запросов списка через Django Debug Toolbar

### 1.1. Что открыть в браузере

1. Откройте `http://127.0.0.1:8001/rides/`.
2. Панель Debug Toolbar находится справа. Если она свёрнута — нажмите на
   значок Django.
3. Примените фильтр по райдеру: в поле «Райдер» введите `Демо`, выберите
   сортировку «дате ↑» и нажмите «Применить».
4. Получится URL:

```text
/rides/?rider=Демо&ordering=date&page=1
```

5. Откройте вкладку **SQL**.

В заголовке панели будет строка вида «SQL-запросы из 1 соединения». Это значит
«одно соединение с БД», а не «один запрос». Ниже — список всех SQL-запросов
текущего HTTP-запроса.

### 1.2. Какие запросы видны на первой странице

Для URL `/rides/?rider=Демо&ordering=date&page=1` панель показывает **4
запроса**:

| № | Запрос | Назначение |
|---|---|---|
| 1 | `SELECT COUNT(*) ... WHERE rider LIKE '%Демо%'` | общее число записей для пагинатора |
| 2 | `SELECT ... FROM ride JOIN route ... LIMIT 10` | текущая страница списка |
| 3 | `SELECT COUNT(DISTINCT route.id), COUNT(DISTINCT ride.id) ...` | счётчики футера из контекстного процессора |
| 4 | `SELECT ... FROM route ORDER BY title` | варианты выпадающего списка «Маршрут» |

Запросы 3 и 4 — ожидаемые дополнительные: они не относятся к пагинации, но
нужны странице.

#### Запрос подсчёта

```sql
SELECT COUNT(*) AS "__count"
FROM "velotrack_ride"
WHERE "velotrack_ride"."rider" LIKE '%Демо%' ESCAPE '\'
```

Он возвращает одно число — `12`. Это `page_obj.paginator.count`.

Зачем он нужен:

- `Paginator.num_pages` = `ceil(count / paginate_by)` — без общего числа
  нельзя узнать, сколько страниц;
- `page_obj.start_index()` и `end_index()` — подсказка «Показаны записи 1–10»;
- шаблон выводит «Найдено поездок: 12»;
- ссылки «Назад» / «Вперёд» показываются только если страниц больше одной.

Django вызывает `queryset.count()`, а `count()` убирает `ORDER BY`: для
подсчёта порядок не нужен. Поэтому в SQL нет `ORDER BY`, хотя список
сортируется.

#### Запрос текущей страницы

Сокращённо:

```sql
SELECT "velotrack_ride"."id", ..., "velotrack_route"."title", ...,
       "velotrack_result"."avg_speed_kmh", ...
FROM "velotrack_ride"
INNER JOIN "velotrack_route"
    ON ("velotrack_ride"."route_id" = "velotrack_route"."id")
LEFT OUTER JOIN "auth_user"
    ON ("velotrack_ride"."created_by_id" = "auth_user"."id")
LEFT OUTER JOIN "velotrack_result"
    ON ("velotrack_ride"."id" = "velotrack_result"."ride_id")
WHERE "velotrack_ride"."rider" LIKE '%Демо%' ESCAPE '\'
ORDER BY "velotrack_ride"."date" ASC, "velotrack_ride"."id" ASC
LIMIT 10
```

Это и есть получение текущей страницы:

- `WHERE` — фильтр по райдеру;
- `ORDER BY` — выбранная сортировка плюс `id` для стабильного порядка;
- `LIMIT 10` — только 10 строк текущей страницы;
- `JOIN` — `select_related("route", "result", "created_by")` из
  `RideListView.get_queryset()`.

`INNER JOIN` к маршруту: `Ride.route` обязателен. `LEFT OUTER JOIN` к
результату и пользователю: эти связи необязательные.

### 1.3. Переход на вторую страницу

Нажмите «Вперёд →». URL станет:

```text
/rides/?rider=Демо&ordering=date&page=2
```

В панели снова 4 запроса, но меняется главный:

```sql
SELECT COUNT(*) AS "__count"
FROM "velotrack_ride"
WHERE "velotrack_ride"."rider" LIKE '%Демо%' ESCAPE '\'
```

```sql
SELECT ... FROM "velotrack_ride" ...
WHERE "velotrack_ride"."rider" LIKE '%Демо%' ESCAPE '\'
ORDER BY "velotrack_ride"."date" ASC, "velotrack_ride"."id" ASC
LIMIT 2 OFFSET 10
```

Почему `LIMIT 2`, а не `LIMIT 10`:

- всего 12 записей;
- страница 2 начинается с индекса 10;
- Django берёт срез `queryset[10:12]`;
- остаток страницы — 2 записи.

Формула:

```text
offset = (page - 1) * page_size
limit  = min(page_size, count - offset)
```

Для страницы 1: `offset=0`, `limit=10`.
Для страницы 2: `offset=10`, `limit=2`.

Запрос `COUNT` на второй странице повторяется, потому что каждый HTTP-запрос
обрабатывается заново: пагинатор снова должен знать общее число записей,
чтобы проверить номер страницы и построить ссылки.

### 1.4. Какие дополнительные запросы ожидаемы

Ожидаемые запросы помимо `COUNT` и `SELECT` страницы:

1. **Счётчики футера.** Контекстный процессор
   `velotrack.context_processors.velotrack_context` выполняет агрегат:

   ```sql
   SELECT COUNT(DISTINCT "velotrack_route"."id") AS "routes_total",
          COUNT(DISTINCT "velotrack_ride"."id") AS "rides_total"
   FROM "velotrack_route"
   LEFT OUTER JOIN "velotrack_ride"
       ON ("velotrack_route"."id" = "velotrack_ride"."route_id")
   ```

   Он нужен для `routes_total` и `rides_total` в футере на каждой странице.

2. **Список маршрутов для фильтра.** Форма фильтра выводит выпадающий список:

   ```sql
   SELECT "velotrack_route"."id", "velotrack_route"."title", ...
   FROM "velotrack_route"
   ORDER BY "velotrack_route"."title" ASC
   ```

   Это один запрос, а не запрос на каждый маршрут: шаблон итерируется по уже
   загруженному QuerySet.

3. **Сессия и пользователь** — если вы вошли в систему. Для анонимного
   пользователя их нет. Это тоже ожидаемые запросы, а не N+1.

Итого для анонимного пользователя: 4 запроса. Для авторизованного может быть
5–6 — за счёт сессии и `auth_user`.

### 1.5. Какие запросы свидетельствуют о повторной загрузке связанных объектов

Тревожный признак — одинаковые запросы к связанным таблицам, повторяющиеся
для каждой строки списка. Примеры N+1:

```sql
SELECT ... FROM "velotrack_route" WHERE "velotrack_route"."id" = 1 LIMIT 21
SELECT ... FROM "velotrack_route" WHERE "velotrack_route"."id" = 2 LIMIT 21
...
SELECT ... FROM "velotrack_result" WHERE "velotrack_result"."ride_id" = 1 LIMIT 21
SELECT ... FROM "velotrack_result" WHERE "velotrack_result"."ride_id" = 2 LIMIT 21
...
```

Если в панели SQL на 10 строк списка появляется 10 запросов к `route` или 10
запросов к `result` — это N+1. Причина: шаблон или сервис обращается к
`ride.route` / `ride.result` для каждого объекта, а QuerySet не загрузил
связи заранее.

В проекте это уже исправлено:

```python
queryset = Ride.objects.select_related(
    "route", "result", "created_by"
)
```

Проверка в Shell на 10 временных поездках:

```python
from django.db import connection
from django.test.utils import CaptureQueriesContext

from velotrack.models import Ride

# Без select_related.
with CaptureQueriesContext(connection) as ctx:
    rides = list(Ride.objects.filter(rider__startswith="Демо").order_by("id"))
    for ride in rides:
        _ = ride.route.title
        _ = getattr(ride, "result", None)
print(len(ctx.captured_queries))      # 21

# С select_related.
with CaptureQueriesContext(connection) as ctx:
    rides = list(
        Ride.objects.filter(rider__startswith="Демо")
        .select_related("route", "result", "created_by")
        .order_by("id")
    )
    for ride in rides:
        _ = ride.route.title
        _ = getattr(ride, "result", None)
print(len(ctx.captured_queries))      # 1
```

Почему 21: 1 запрос на список + 10 запросов на `route` + 10 запросов на
`result`. С `select_related` всё приходит одним запросом с JOIN.

Как показать это в браузере:

1. В `velotrack/views.py` временно закомментируйте `select_related`:

   ```python
   queryset = Ride.objects.all()
   ```

2. Обновите `/rides/?rider=Демо`.
3. В панели SQL появятся десятки однотипных запросов.
4. Верните `select_related` и убедитесь, что остались 4 запроса.

### 1.6. `COUNT` с JOIN и подзапросом

Если фильтр затрагивает связанную таблицу, `COUNT` тоже содержит JOIN.
Например, `/rides/?min_speed=20`:

```sql
SELECT COUNT(*) AS "__count"
FROM "velotrack_ride"
INNER JOIN "velotrack_result"
    ON ("velotrack_ride"."id" = "velotrack_result"."ride_id")
WHERE "velotrack_result"."avg_speed_kmh" >= '20'
```

Для списка маршрутов `/routes/?surface=Асфальт&min_distance=20` запрос
сложнее:

```sql
SELECT COUNT(*) FROM (
    SELECT ...
    FROM "velotrack_route"
    LEFT OUTER JOIN "velotrack_ride" ...
    LEFT OUTER JOIN "velotrack_result" ...
    WHERE "velotrack_route"."surface" = 'Асфальт'
      AND "velotrack_route"."distance_km" >= '20'
    GROUP BY "velotrack_route"."id", 1
) subquery
```

Причина — аннотации `rides_count`, `avg_speed`, `climb_per_km` и `GROUP BY`.
JOIN может дать несколько строк на один маршрут, поэтому Django считает не
строки соединения, а группы, оборачивая выборку в подзапрос. Это корректно:
`COUNT(*)` по подзапросу возвращает число уникальных маршрутов, а не число
поездок.

### 1.7. Что сказать преподавателю

> Я открываю список поездок с фильтром по райдеру и перехожу на вторую
> страницу. На вкладке SQL видно два ключевых запроса: `COUNT(*)` считает
> общее число записей для пагинатора, а `SELECT ... LIMIT ... OFFSET ...`
> выбирает только текущую страницу. На первой странице `LIMIT 10`, на
> второй — `LIMIT 2 OFFSET 10`, потому что всего 12 записей. Дополнительно
> выполняются агрегат контекстного процессора для счётчиков футера и запрос
> списка маршрутов для фильтра. Если бы для каждой строки появлялся отдельный
> `SELECT` к `route` или `result`, это был бы N+1; в проекте он устранён
> через `select_related`.

---

## 2. Совместная работа фильтрации, сортировки и пагинации

### 2.1. Сценарий в браузере

Используем те же 12 временных поездок.

1. Откройте `/rides/`.
2. Задайте:
   - «Дата с»: `2026-11-01`;
   - «Дата по»: `2026-11-30`;
   - «Сортировка»: «дате ↓».
3. Нажмите «Применить».

URL:

```text
/rides/?date_from=2026-11-01&date_to=2026-11-30&ordering=-date&page=1
```

На странице:

```text
Найдено поездок: 12. Показаны записи 1–10.
```

Первая строка — `2026-11-12`, последняя на странице — `2026-11-03`: сортировка
по убыванию даты работает.

4. Нажмите «Вперёд →».

URL:

```text
/rides/?date_from=2026-11-01&date_to=2026-11-30&ordering=-date&page=2
```

На странице:

```text
Найдено поездок: 12. Показаны записи 11–12.
```

Остались две поездки: `2026-11-02` и `2026-11-01`. Фильтр по датам и
сортировка сохранились, изменился только номер страницы.

### 2.2. Что сохраняет параметры

Шаблон `velotrack/templates/velotrack/_pagination.html`:

```django
{% if page_obj.paginator.num_pages > 1 %}
<nav class="pagination" aria-label="Навигация по страницам">
    {% if page_obj.has_previous %}
    <a class="pagination-link"
       href="{% querystring page=page_obj.previous_page_number %}">← Назад</a>
    {% else %}
    <span class="pagination-link is-disabled">← Назад</span>
    {% endif %}

    <span class="pagination-info">
        Страница {{ page_obj.number }} из {{ page_obj.paginator.num_pages }}
        (всего {{ page_obj.paginator.count }})
    </span>

    {% if page_obj.has_next %}
    <a class="pagination-link"
       href="{% querystring page=page_obj.next_page_number %}">Вперёд →</a>
    {% else %}
    <span class="pagination-link is-disabled">Вперёд →</span>
    {% endif %}
</nav>
{% endif %}
```

`{% querystring %}` — встроенный тег Django. Он берёт текущий `request.GET`,
заменяет только указанный параметр (`page`) и сохраняет остальные:
`date_from`, `date_to`, `ordering`, `rider`, `route`, `status`, `min_speed`.

Фактический HTML ссылки на вторую страницу:

```html
<a class="pagination-link"
   href="?date_from=2026-11-01&amp;date_to=2026-11-30&amp;ordering=-date&amp;page=2">
   Вперёд →
</a>
```

Кириллица в параметрах URL-кодируется автоматически:

```text
?rider=%D0%94%D0%B5%D0%BC%D0%BE&ordering=date&page=2
```

Это тот же `rider=Демо`, только в процентной кодировке.

Если бы ссылку строили вручную как `?page=2`, фильтр и сортировка потерялись
бы. Если бы делали `?{{ request.GET.urlencode }}&page=2`, параметр `page`
мог бы продублироваться. `{% querystring %}` заменяет его корректно.

### 2.3. Код пагинации

`velotrack/views.py`:

```python
class SafePaginationMixin:
    page_kwarg = "page"

    def paginate_queryset(self, queryset, page_size):
        paginator = Paginator(
            queryset,
            page_size,
            orphans=self.get_paginate_orphans(),
            allow_empty_first_page=self.get_allow_empty(),
        )
        page_obj = paginator.get_page(
            self.request.GET.get(self.page_kwarg, 1)
        )
        return (
            paginator,
            page_obj,
            page_obj.object_list,
            page_obj.has_other_pages(),
        )
```

```python
class RideListView(SafePaginationMixin, ListView):
    model = Ride
    template_name = "velotrack/rides.html"
    context_object_name = "ride_rows"
    paginate_by = 10

    def get_queryset(self):
        queryset = Ride.objects.select_related(
            "route", "result", "created_by"
        )
        # ... фильтры ...
        ordering = self._get_ordering()
        return queryset.order_by(ordering, "id")
```

Порядок работы:

1. `get_queryset()` применяет фильтры (`filter`, `exclude`, методы
   менеджера).
2. Затем вызывает `order_by(ordering, "id")`.
3. `ListView` передаёт готовый QuerySet в `paginate_queryset()`.
4. `Paginator` считает `count`, проверяет номер страницы и возвращает срез.
5. Шаблон выводит только `page_obj.object_list`.

Именно поэтому фильтр, сортировка и пагинация работают вместе: пагинатор
делит уже отфильтрованный и отсортированный набор, а не исходную таблицу.

`get_page()` вместо `page()` выбран намеренно:

- `page=abc` → первая страница;
- `page=999` → последняя страница;
- `page=0` или отрицательное число → последняя страница;
- пустой результат → пустая страница без ошибки 404.

Проверено на 12 записях:

| URL | Страница | Записей | Диапазон |
|---|---|---|---|
| `?page=1` | 1 | 10 | 1–10 |
| `?page=2` | 2 | 2 | 11–12 |
| `?page=3` | 2 | 2 | 11–12 |
| `?page=999` | 2 | 2 | 11–12 |
| `?page=abc` | 1 | 10 | 1–10 |

### 2.4. Как размер страницы влияет на число страниц

Размер задаётся атрибутом `paginate_by` в представлении, а не GET-параметром:

```python
paginate_by = 10
```

При 12 записях:

| `paginate_by` | Страниц | Записей на странице | SQL последней страницы |
|---|---|---|---|
| 10 | 2 | 10 и 2 | `LIMIT 2 OFFSET 10` |
| 5 | 3 | 5, 5 и 2 | `LIMIT 2 OFFSET 10` |
| 20 | 1 | 12 | `LIMIT 12` |

Формула числа страниц:

```text
num_pages = ceil(count / paginate_by)
```

- `count` не меняется: фильтр тот же, записей по-прежнему 12;
- меняется только `LIMIT` и количество страниц;
- чем больше `paginate_by`, тем меньше страниц, но каждая страница тяжелее;
- чем меньше `paginate_by`, тем больше запросов к БД при листании, но меньше
  данных в одном ответе.

Проверка без редактирования файла — временно изменить атрибут класса в Shell:

```python
from django.test import Client
from velotrack.views import RideListView

RideListView.paginate_by = 5
response = Client().get("/rides/?rider=Демо&ordering=date&page=2")
page = response.context["page_obj"]
print(page.paginator.count)        # 12
print(page.paginator.num_pages)    # 3
print(page.start_index(), page.end_index())   # 6 10
print(len(response.context["ride_rows"]))     # 5

RideListView.paginate_by = 10      # вернуть обратно
```

В реальном коде просто измените `paginate_by` в `RideListView` и перезапустите
сервер. Если хотите управлять размером из GET, добавьте параметр `per_page`,
но обязательно проверяйте его по белому списку (например, 5, 10, 20), иначе
пользователь сможет запросить `per_page=100000` и получить тяжёлый ответ.

### 2.5. Почему сортировка должна быть стабильной

В представлении используется:

```python
return queryset.order_by(ordering, "id")
```

Второй ключ `id` нужен, потому что даты могут совпадать. Без него СУБД может
вернуть одинаковые даты в разном порядке, и при переходе между страницами
одна запись может появиться дважды, а другая — исчезнуть.

Проверка:

```text
/rides/?rider=Демо&ordering=date&page=1
/rides/?rider=Демо&ordering=date&page=2
```

Состав записей на двух страницах не пересекается, потому что порядок
однозначно задан парой `(date, id)`.

### 2.6. Некорректные параметры

`RideListView` проверяет пользовательский ввод:

```text
/rides/?date_from=2026-13-40
```

Ответ 200, в форме сообщение «Дата должна быть в формате ГГГГ-ММ-ДД.»,
фильтр по дате не применяется.

```text
/rides/?ordering=hacker
```

Ответ 200, сообщение «Неизвестное поле сортировки.», сортировка
сбрасывается на `-date`. Произвольная строка не попадает в `order_by()`.

```text
/rides/?page=abc
```

Ответ 200, первая страница. Исключения и 500 нет.

Это важно и для безопасности: нельзя передавать `request.GET["ordering"]`
напрямую в `order_by()` — это ошибка и потенциальный вектор атаки.

### 2.7. Что сказать преподавателю

> Я задаю фильтр по датам и сортировку по убыванию даты, затем перехожу на
> вторую страницу. В ссылке «Вперёд» остаются `date_from`, `date_to` и
> `ordering`, потому что шаблон использует `{% querystring page=... %}`: тег
> заменяет только номер страницы. В коде `Paginator` получает уже
> отфильтрованный и отсортированный QuerySet, считает `count`, проверяет
> номер страницы и возвращает срез. При 12 записях и `paginate_by=10`
> получается 2 страницы: 10 и 2 записи, последний SQL — `LIMIT 2 OFFSET 10`.
> Если уменьшить `paginate_by` до 5, страниц станет 3, но общее число записей
> не изменится.

---

## 3. Демонстрация на 4 минуты

1. Создать 12 временных поездок, открыть `/rides/`.
2. Задать `rider=Демо`, `ordering=date`, страницу 1.
3. Открыть Debug Toolbar → SQL.
4. Показать `COUNT(*)` и `SELECT ... LIMIT 10`; объяснить назначение
   каждого.
5. Показать дополнительные запросы: счётчики футера и список маршрутов.
6. Перейти на страницу 2, показать `LIMIT 2 OFFSET 10`.
7. Показать ссылку «Вперёд» и сохранение `rider`/`ordering`/`page`.
8. Открыть `_pagination.html`, показать `{% querystring %}`.
9. Открыть `views.py`, показать `Paginator`, `get_page()` и `paginate_by`.
10. Временно убрать `select_related`, обновить страницу и показать рост числа
    запросов; вернуть обратно.
11. Удалить временные поездки.

---

## 4. Вероятные вопросы

**Почему на странице 4 запроса, а не 2?**
Два запроса относятся к списку: `COUNT` и `SELECT` страницы. Ещё два — к
оформлению: агрегат контекстного процессора для футера и список маршрутов для
выпадающего фильтра. Это ожидаемые запросы, а не N+1.

**Почему `COUNT` выполняется на каждой странице?**
Каждый HTTP-запрос независим. Пагинатору снова нужно знать общее число
записей, чтобы проверить номер страницы, посчитать `num_pages` и показать
«Показаны записи 11–12».

**Почему на второй странице `LIMIT 2`, а не `LIMIT 10`?**
Всего 12 записей. Срез второй страницы — `[10:12]`, поэтому остаётся 2
строки. Django не запрашивает лишние строки за пределами результата.

**Почему `COUNT` без `ORDER BY`?**
Для подсчёта порядок не важен. Django вызывает `queryset.count()` и очищает
сортировку, чтобы не тратить ресурсы.

**Почему `COUNT` иногда в подзапросе?**
Если в запросе есть JOIN и `GROUP BY`/аннотации, одна запись может дать
несколько строк соединения. Django оборачивает выборку в
`SELECT COUNT(*) FROM (...) subquery`, чтобы посчитать уникальные группы, а
не строки JOIN. Это видно на `/routes/`.

**Что такое N+1?**
Один запрос на список плюс по одному запросу на каждую строку для связанного
объекта. На 10 поездках без `select_related` получается 21 запрос вместо 1.
В панели SQL это выглядит как повторяющиеся `SELECT ... WHERE id = ?`.

**Почему `select_related` использует разные JOIN?**
`route` обязателен, поэтому `INNER JOIN`. `result` и `created_by` могут быть
пустыми, поэтому `LEFT OUTER JOIN`: поездка без результата или без автора
должна остаться в списке.

**Почему пагинация не появляется на текущих данных?**
В базе 2 поездки, `paginate_by=10`, `num_pages=1`. Шаблон выводит навигацию
только при `num_pages > 1`. Для демонстрации создаются 12 временных записей.

**Что будет при `page=999`?**
`Paginator.get_page()` вернёт последнюю страницу, а не 404. Это поведение
`SafePaginationMixin`; стандартный `ListView` мог бы отдать 404.

**Можно ли менять размер страницы через URL?**
Сейчас нет: размер задан в коде. Если добавить `per_page`, его нужно
проверять по белому списку, иначе большой размер страницы перегрузит БД и
ответ.

**Почему `{% querystring %}` лучше ручной сборки URL?**
Он сохраняет все текущие GET-параметры, корректно кодирует кириллицу и
заменяет только `page`. Ручная сборка легко теряет фильтры или дублирует
`page`.

---

## 5. Шпаргалка

### Браузер

```text
/rides/?rider=Демо&ordering=date&page=1
/rides/?rider=Демо&ordering=date&page=2
/rides/?date_from=2026-11-01&date_to=2026-11-30&ordering=-date&page=1
/rides/?date_from=2026-11-01&date_to=2026-11-30&ordering=-date&page=2
/rides/?page=abc
/rides/?page=999
/rides/?ordering=hacker
/routes/?surface=Асфальт&min_distance=20
```

### Ожидаемые запросы для `/rides/?rider=Демо&ordering=date&page=1`

```sql
-- 1. Общее число записей.
SELECT COUNT(*) AS "__count"
FROM "velotrack_ride"
WHERE "velotrack_ride"."rider" LIKE '%Демо%' ESCAPE '\';

-- 2. Текущая страница.
SELECT ... FROM "velotrack_ride"
INNER JOIN "velotrack_route" ON ...
LEFT OUTER JOIN "auth_user" ON ...
LEFT OUTER JOIN "velotrack_result" ON ...
WHERE "velotrack_ride"."rider" LIKE '%Демо%' ESCAPE '\'
ORDER BY "velotrack_ride"."date" ASC, "velotrack_ride"."id" ASC
LIMIT 10;

-- 3. Счётчики футера.
SELECT COUNT(DISTINCT "velotrack_route"."id") AS "routes_total",
       COUNT(DISTINCT "velotrack_ride"."id") AS "rides_total"
FROM "velotrack_route"
LEFT OUTER JOIN "velotrack_ride" ON ...;

-- 4. Список маршрутов для фильтра.
SELECT ... FROM "velotrack_route" ORDER BY "velotrack_route"."title" ASC;
```

### Создание и удаление демо-данных

```python
from datetime import date, timedelta

from velotrack.models import Ride, Route

route = Route.objects.get(pk=1)
for index in range(12):
    Ride.objects.create(
        route=route,
        rider=f"Демо {index + 1}",
        date=date(2026, 11, 1) + timedelta(days=index),
        duration_min=30,
        status=Ride.Status.ACTIVE,
    )

# После демонстрации.
Ride.objects.filter(rider__startswith="Демо ").delete()
```

### Проверка количества запросов без браузера

```python
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

with CaptureQueriesContext(connection) as ctx:
    response = Client().get("/rides/?rider=Демо&ordering=date&page=1")

print(len(ctx.captured_queries))    # 4
for query in ctx.captured_queries:
    print(" ".join(query["sql"].split())[:200])
```

### Проверка размера страницы

```python
from django.test import Client
from velotrack.views import RideListView

RideListView.paginate_by = 5
response = Client().get("/rides/?rider=Демо&ordering=date&page=2")
page = response.context["page_obj"]
print(page.paginator.count)          # 12
print(page.paginator.num_pages)      # 3
print(page.start_index(), page.end_index())   # 6 10
RideListView.paginate_by = 10
```

---

## 6. Примечания

- Все SQL-запросы и числа в файле получены на текущей локальной базе.
- Временные поездки создаются с префиксом `Демо ` и удаляются одним
  фильтром; реальные записи не затрагиваются.
- Если статусы были сброшены через `import_json --clear`, для демонстрации
  это не важно: фильтр по райдеру и датам от статуса не зависит.
- Debug Toolbar не показывается в тестах, потому что тестовый раннер
  выставляет `DEBUG=False`, а `show_toolbar()` возвращает `False`.
- Задания Яндекс Практикума по ПР10 не выполнялись: проект развивается как
  индивидуальный.
