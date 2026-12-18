from museum.models import ExcursionRequest


def studio(request):
    """Число новых заявок — для значка в меню кабинета (только на страницах кабинета)."""
    if not request.path.startswith("/studio/") or not getattr(request, "user", None) or not request.user.is_staff:
        return {}
    return {"studio_new_requests": ExcursionRequest.objects.filter(status="new").count()}
