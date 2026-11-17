"""Единые JSON-ответы, ошибки и пагинация REST API."""

from django.http import JsonResponse


class APIResponse:
    """Фабрика JSON-ответов и ошибок REST API."""

    @staticmethod
    def json(data, *, status: int = 200, headers: dict | None = None):
        response = JsonResponse(
            data,
            status=status,
            safe=False,
            json_dumps_params={"ensure_ascii": False},
        )
        response["X-Content-Type-Options"] = "nosniff"
        if headers:
            for name, value in headers.items():
                response[name] = value
        return response

    @classmethod
    def error(
        cls,
        code: str,
        message: str,
        *,
        status: int = 400,
        details: dict | None = None,
        headers: dict | None = None,
    ):
        payload = {
            "error": {
                "code": code,
                "message": message,
            }
        }
        if details:
            payload["error"]["details"] = details
        return cls.json(payload, status=status, headers=headers)

    @classmethod
    def validation_error(cls, details: dict):
        return cls.error(
            "validation_error",
            "Переданные данные не прошли валидацию.",
            status=400,
            details=details,
        )

    @classmethod
    def unauthorized(cls, message: str = "Требуется аутентификация."):
        return cls.error(
            "authentication_required",
            message,
            status=401,
            headers={"WWW-Authenticate": 'Basic realm="VeloTrack API"'},
        )

    @classmethod
    def forbidden(cls, message: str = "Недостаточно прав."):
        return cls.error("permission_denied", message, status=403)

    @classmethod
    def not_found(cls, message: str = "Объект не найден."):
        return cls.error("not_found", message, status=404)

    @classmethod
    def conflict(cls, message: str, details: dict | None = None):
        return cls.error("conflict", message, status=409, details=details)

    @classmethod
    def method_not_allowed(cls, allowed: set[str]):
        allowed_header = ", ".join(sorted(allowed))
        return cls.error(
            "method_not_allowed",
            f"Метод не поддерживается. Доступны: {allowed_header}.",
            status=405,
            headers={"Allow": allowed_header},
        )

    @staticmethod
    def _page_url(request, limit: int, offset: int) -> str:
        params = request.GET.copy()
        params["limit"] = limit
        params["offset"] = offset
        return request.build_absolute_uri(
            f"{request.path}?{params.urlencode()}"
        )

    @classmethod
    def paginated(
        cls,
        request,
        queryset,
        serializer,
        *,
        limit: int,
        offset: int,
    ):
        total = queryset.count()
        items = list(queryset[offset:offset + limit])
        next_url = None
        if offset + limit < total:
            next_url = cls._page_url(request, limit, offset + limit)
        previous_url = None
        if offset > 0:
            previous_url = cls._page_url(request, limit, max(0, offset - limit))
        return cls.json({
            "count": total,
            "next": next_url,
            "previous": previous_url,
            "results": [serializer(item) for item in items],
        })
