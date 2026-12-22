"""Контекстный процессор навигации пользователя."""


def navigation_context(request) -> dict:
    """Признак менеджера поездок для шаблонов."""
    user = request.user
    is_manager = (
        user.is_authenticated
        and (
            user.is_superuser
            or user.has_perm("velotrack.change_ride")
            or user.has_perm("velotrack.cancel_ride")
        )
    )
    return {"is_manager": is_manager}
