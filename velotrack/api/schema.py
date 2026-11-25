"""Описание OpenAPI 3.0 и список эндпоинтов для страницы документации."""

API_ENDPOINTS = [
    {
        "method": "GET",
        "path": "/api/v1/",
        "description": "Точка входа, список ресурсов и ссылки.",
        "auth": "нет",
    },
    {
        "method": "GET",
        "path": "/api/v1/routes/",
        "description": "Список маршрутов. Фильтры: surface, search, "
                       "min_distance, max_distance, without_rides, "
                       "available_on, ordering, limit, offset.",
        "auth": "нет",
    },
    {
        "method": "POST",
        "path": "/api/v1/routes/",
        "description": "Создать маршрут: title, distance_km, "
                       "elevation_gain_m, surface.",
        "auth": "Basic",
    },
    {
        "method": "GET",
        "path": "/api/v1/routes/{id}/",
        "description": "Карточка маршрута.",
        "auth": "нет",
    },
    {
        "method": "PUT/PATCH",
        "path": "/api/v1/routes/{id}/",
        "description": "Полностью или частично обновить маршрут.",
        "auth": "Basic",
    },
    {
        "method": "DELETE",
        "path": "/api/v1/routes/{id}/",
        "description": "Удалить маршрут без поездок.",
        "auth": "Basic + staff",
    },
    {
        "method": "GET",
        "path": "/api/v1/rides/",
        "description": "Список поездок. Фильтры: route_id, surface, rider, "
                       "search, date_from, date_to, status, min_speed, "
                       "ordering, limit, offset.",
        "auth": "нет",
    },
    {
        "method": "POST",
        "path": "/api/v1/rides/",
        "description": "Создать поездку. Если передать avg_hr и max_hr, "
                       "результат рассчитается сразу.",
        "auth": "Basic",
    },
    {
        "method": "GET",
        "path": "/api/v1/rides/{id}/",
        "description": "Карточка поездки с результатом.",
        "auth": "нет",
    },
    {
        "method": "PUT/PATCH",
        "path": "/api/v1/rides/{id}/",
        "description": "Обновить поездку; результат пересчитывается "
                       "при изменении маршрута, длительности или пульса.",
        "auth": "Basic",
    },
    {
        "method": "DELETE",
        "path": "/api/v1/rides/{id}/",
        "description": "Удалить поездку вместе с результатом.",
        "auth": "Basic",
    },
    {
        "method": "GET",
        "path": "/api/v1/results/",
        "description": "Список результатов. Фильтры: ride_id, route_id, "
                       "min_speed, max_speed, ordering, limit, offset.",
        "auth": "нет",
    },
    {
        "method": "POST",
        "path": "/api/v1/results/",
        "description": "Рассчитать результат для поездки: ride_id, "
                       "avg_hr, max_hr.",
        "auth": "Basic",
    },
    {
        "method": "GET",
        "path": "/api/v1/results/{id}/",
        "description": "Карточка результата.",
        "auth": "нет",
    },
    {
        "method": "PUT/PATCH",
        "path": "/api/v1/results/{id}/",
        "description": "Пересчитать результат при изменении пульса.",
        "auth": "Basic",
    },
    {
        "method": "DELETE",
        "path": "/api/v1/results/{id}/",
        "description": "Удалить результат.",
        "auth": "Basic",
    },
    {
        "method": "GET",
        "path": "/api/v1/best/",
        "description": "Лучший результат по средней скорости.",
        "auth": "нет",
    },
    {
        "method": "GET",
        "path": "/api/v1/health/",
        "description": "Проверка доступности приложения и БД.",
        "auth": "нет",
    },
    {
        "method": "GET",
        "path": "/api/v1/schema/",
        "description": "OpenAPI 3.0 схема в JSON.",
        "auth": "нет",
    },
]


def _object_schema(properties: dict, required: list[str] | None = None) -> dict:
    schema = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


def build_schema(request) -> dict:
    server = request.build_absolute_uri("/").rstrip("/")
    route = _object_schema({
        "id": {"type": "integer", "readOnly": True},
        "title": {"type": "string", "maxLength": 120},
        "slug": {"type": "string", "readOnly": True},
        "url": {"type": "string", "readOnly": True},
        "distance_km": {"type": "number", "minimum": 0.01},
        "elevation_gain_m": {"type": "integer", "minimum": 0},
        "is_long": {"type": "boolean", "readOnly": True},
        "surface": {
            "type": "string",
            "enum": ["Асфальт", "Гравий", "Грунт", "Другое"],
        },
        "surface_slug": {"type": "string", "readOnly": True},
        "created_at": {"type": "string", "format": "date-time", "readOnly": True},
        "updated_at": {"type": "string", "format": "date-time", "readOnly": True},
    })
    result = _object_schema({
        "id": {"type": "integer", "readOnly": True},
        "ride_id": {"type": "integer"},
        "avg_speed_kmh": {"type": "number", "readOnly": True},
        "avg_hr": {"type": "integer", "minimum": 30, "maximum": 250},
        "max_hr": {"type": "integer", "minimum": 30, "maximum": 250},
        "hr_zone": {"type": "string", "readOnly": True},
        "calories": {"type": "integer", "readOnly": True},
        "created_at": {"type": "string", "format": "date-time", "readOnly": True},
        "updated_at": {"type": "string", "format": "date-time", "readOnly": True},
    })
    ride = _object_schema({
        "id": {"type": "integer", "readOnly": True},
        "route_id": {"type": "integer"},
        "route": {"$ref": "#/components/schemas/Route"},
        "rider": {"type": "string", "maxLength": 80},
        "date": {"type": "string", "format": "date"},
        "duration_min": {"type": "integer", "minimum": 1},
        "status": {
            "type": "string",
            "enum": ["active", "cancelled", "completed"],
            "default": "active",
        },
        "status_label": {"type": "string", "readOnly": True},
        "created_by": {"type": "string", "nullable": True, "readOnly": True},
        "result": {
            "oneOf": [
                {"$ref": "#/components/schemas/Result"},
                {"type": "null"},
            ]
        },
        "created_at": {"type": "string", "format": "date-time", "readOnly": True},
        "updated_at": {"type": "string", "format": "date-time", "readOnly": True},
    })
    error = _object_schema({
        "error": _object_schema({
            "code": {"type": "string"},
            "message": {"type": "string"},
            "details": {"type": "object"},
        }, ["code", "message"]),
    }, ["error"])

    def list_response(ref: str, description: str) -> dict:
        return {
            "description": description,
            "content": {
                "application/json": {
                    "schema": _object_schema({
                        "count": {"type": "integer"},
                        "next": {"type": "string", "nullable": True},
                        "previous": {"type": "string", "nullable": True},
                        "results": {
                            "type": "array",
                            "items": {"$ref": f"#/components/schemas/{ref}"},
                        },
                    }),
                },
            },
        }

    def body(ref: str) -> dict:
        return {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {"$ref": f"#/components/schemas/{ref}"},
                },
            },
        }

    def response(ref: str, description: str) -> dict:
        return {
            "description": description,
            "content": {
                "application/json": {
                    "schema": {"$ref": f"#/components/schemas/{ref}"},
                },
            },
        }

    common_errors = {
        "400": response("Error", "Ошибка валидации"),
        "401": response("Error", "Требуется аутентификация"),
        "404": response("Error", "Объект не найден"),
        "405": response("Error", "Метод не поддерживается"),
        "429": response("Error", "Превышен лимит запросов"),
    }

    return {
        "openapi": "3.0.3",
        "info": {
            "title": "VeloTrack API",
            "version": "1.0.0",
            "description": (
                "REST API для маршрутов, поездок и результатов телеметрии. "
                "Изменение данных — HTTP Basic; удаление маршрутов — staff. "
                "Действует ограничение частоты запросов (120 запросов в минуту "
                "по умолчанию)."
            ),
        },
        "servers": [{"url": server}],
        "paths": {
            "/api/v1/routes/": {
                "get": {
                    "summary": "Список маршрутов",
                    "parameters": [
                        {"name": "surface", "in": "query", "schema": {"type": "string"}},
                        {"name": "search", "in": "query", "schema": {"type": "string"}},
                        {"name": "min_distance", "in": "query", "schema": {"type": "number"}},
                        {"name": "max_distance", "in": "query", "schema": {"type": "number"}},
                        {"name": "without_rides", "in": "query", "schema": {"type": "boolean"}},
                        {"name": "available_on", "in": "query", "schema": {"type": "string", "format": "date"}},
                        {"name": "ordering", "in": "query", "schema": {"type": "string"}},
                        {"name": "limit", "in": "query", "schema": {"type": "integer", "default": 20, "maximum": 100}},
                        {"name": "offset", "in": "query", "schema": {"type": "integer", "default": 0}},
                    ],
                    "responses": {
                        "200": list_response("Route", "Список маршрутов"),
                        **common_errors,
                    },
                },
                "post": {
                    "summary": "Создать маршрут",
                    "security": [{"basicAuth": []}],
                    "requestBody": body("RouteInput"),
                    "responses": {
                        "201": response("Route", "Маршрут создан"),
                        **common_errors,
                    },
                },
            },
            "/api/v1/routes/{id}/": {
                "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}}],
                "get": {
                    "summary": "Карточка маршрута",
                    "responses": {"200": response("Route", "Маршрут"), **common_errors},
                },
                "put": {
                    "summary": "Заменить маршрут",
                    "security": [{"basicAuth": []}],
                    "requestBody": body("RouteInput"),
                    "responses": {"200": response("Route", "Маршрут обновлён"), **common_errors},
                },
                "patch": {
                    "summary": "Частично обновить маршрут",
                    "security": [{"basicAuth": []}],
                    "requestBody": body("RouteInput"),
                    "responses": {"200": response("Route", "Маршрут обновлён"), **common_errors},
                },
                "delete": {
                    "summary": "Удалить маршрут (staff)",
                    "security": [{"basicAuth": []}],
                    "responses": {"204": {"description": "Удалено"}, **common_errors, "403": response("Error", "Нет прав"), "409": response("Error", "Есть связанные поездки")},
                },
            },
            "/api/v1/rides/": {
                "get": {
                    "summary": "Список поездок",
                    "parameters": [
                        {"name": "route_id", "in": "query", "schema": {"type": "integer"}},
                        {"name": "surface", "in": "query", "schema": {"type": "string"}},
                        {"name": "rider", "in": "query", "schema": {"type": "string"}},
                        {"name": "search", "in": "query", "schema": {"type": "string"}},
                        {"name": "date_from", "in": "query", "schema": {"type": "string", "format": "date"}},
                        {"name": "date_to", "in": "query", "schema": {"type": "string", "format": "date"}},
                        {"name": "status", "in": "query", "schema": {"type": "string", "enum": ["active", "cancelled", "completed"]}},
                        {"name": "min_speed", "in": "query", "schema": {"type": "number"}},
                        {"name": "ordering", "in": "query", "schema": {"type": "string"}},
                        {"name": "limit", "in": "query", "schema": {"type": "integer", "default": 20, "maximum": 100}},
                        {"name": "offset", "in": "query", "schema": {"type": "integer", "default": 0}},
                    ],
                    "responses": {"200": list_response("Ride", "Список поездок"), **common_errors},
                },
                "post": {
                    "summary": "Создать поездку",
                    "security": [{"basicAuth": []}],
                    "requestBody": body("RideInput"),
                    "responses": {"201": response("Ride", "Поездка создана"), **common_errors},
                },
            },
            "/api/v1/rides/{id}/": {
                "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}}],
                "get": {
                    "summary": "Карточка поездки",
                    "responses": {"200": response("Ride", "Поездка"), **common_errors},
                },
                "put": {
                    "summary": "Заменить поездку",
                    "security": [{"basicAuth": []}],
                    "requestBody": body("RideInput"),
                    "responses": {"200": response("Ride", "Поездка обновлена"), **common_errors},
                },
                "patch": {
                    "summary": "Частично обновить поездку",
                    "security": [{"basicAuth": []}],
                    "requestBody": body("RideInput"),
                    "responses": {"200": response("Ride", "Поездка обновлена"), **common_errors},
                },
                "delete": {
                    "summary": "Удалить поездку",
                    "security": [{"basicAuth": []}],
                    "responses": {"204": {"description": "Удалено"}, **common_errors, "403": response("Error", "Нет прав")},
                },
            },
            "/api/v1/results/": {
                "get": {
                    "summary": "Список результатов",
                    "parameters": [
                        {"name": "ride_id", "in": "query", "schema": {"type": "integer"}},
                        {"name": "route_id", "in": "query", "schema": {"type": "integer"}},
                        {"name": "min_speed", "in": "query", "schema": {"type": "number"}},
                        {"name": "max_speed", "in": "query", "schema": {"type": "number"}},
                        {"name": "ordering", "in": "query", "schema": {"type": "string"}},
                        {"name": "limit", "in": "query", "schema": {"type": "integer", "default": 20, "maximum": 100}},
                        {"name": "offset", "in": "query", "schema": {"type": "integer", "default": 0}},
                    ],
                    "responses": {"200": list_response("Result", "Список результатов"), **common_errors},
                },
                "post": {
                    "summary": "Рассчитать результат",
                    "security": [{"basicAuth": []}],
                    "requestBody": body("ResultInput"),
                    "responses": {"201": response("Result", "Результат создан"), **common_errors, "409": response("Error", "Результат уже есть")},
                },
            },
            "/api/v1/results/{id}/": {
                "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}}],
                "get": {
                    "summary": "Карточка результата",
                    "responses": {"200": response("Result", "Результат"), **common_errors},
                },
                "put": {
                    "summary": "Заменить результат",
                    "security": [{"basicAuth": []}],
                    "requestBody": body("ResultInput"),
                    "responses": {"200": response("Result", "Результат обновлён"), **common_errors},
                },
                "patch": {
                    "summary": "Пересчитать результат",
                    "security": [{"basicAuth": []}],
                    "requestBody": body("ResultInput"),
                    "responses": {"200": response("Result", "Результат обновлён"), **common_errors},
                },
                "delete": {
                    "summary": "Удалить результат",
                    "security": [{"basicAuth": []}],
                    "responses": {"204": {"description": "Удалено"}, **common_errors, "403": response("Error", "Нет прав")},
                },
            },
            "/api/v1/best/": {
                "get": {
                    "summary": "Лучший результат",
                    "responses": {
                        "200": _object_schema({
                            "best": {
                                "oneOf": [
                                    {"$ref": "#/components/schemas/Result"},
                                    {"type": "null"},
                                ]
                            },
                            "ride": {
                                "oneOf": [
                                    {"$ref": "#/components/schemas/Ride"},
                                    {"type": "null"},
                                ]
                            },
                            "route": {
                                "oneOf": [
                                    {"$ref": "#/components/schemas/Route"},
                                    {"type": "null"},
                                ]
                            },
                        }),
                        **common_errors,
                    },
                },
            },
            "/api/v1/health/": {
                "get": {
                    "summary": "Healthcheck",
                    "responses": {
                        "200": {"description": "Приложение и БД доступны"},
                        "503": {"description": "БД недоступна"},
                    },
                },
            },
        },
        "components": {
            "securitySchemes": {
                "basicAuth": {"type": "http", "scheme": "basic"},
            },
            "schemas": {
                "Route": route,
                "RouteInput": _object_schema(
                    {
                        "title": {"type": "string", "maxLength": 120},
                        "distance_km": {"type": "number", "minimum": 0.01},
                        "elevation_gain_m": {"type": "integer", "minimum": 0},
                        "surface": {"type": "string"},
                    },
                    ["title", "distance_km"],
                ),
                "Ride": ride,
                "RideInput": _object_schema(
                    {
                        "route_id": {"type": "integer"},
                        "rider": {"type": "string", "maxLength": 80},
                        "date": {"type": "string", "format": "date"},
                        "duration_min": {"type": "integer", "minimum": 1},
                        "avg_hr": {"type": "integer", "minimum": 30, "maximum": 250},
                        "max_hr": {"type": "integer", "minimum": 30, "maximum": 250},
                    },
                    ["route_id", "rider", "date", "duration_min"],
                ),
                "Result": result,
                "ResultInput": _object_schema(
                    {
                        "ride_id": {"type": "integer"},
                        "avg_hr": {"type": "integer", "minimum": 30, "maximum": 250},
                        "max_hr": {"type": "integer", "minimum": 30, "maximum": 250},
                    },
                    ["ride_id", "avg_hr", "max_hr"],
                ),
                "Error": error,
            },
        },
    }
