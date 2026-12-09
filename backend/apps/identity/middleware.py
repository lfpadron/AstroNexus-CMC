from collections.abc import Callable

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render

from .authorization import request_context
from .models import PortalSession
from .sessions import end_session, touch_session

PUBLIC_ROUTES = {
    "/portal/login/",
    "/portal/activate/",
    "/portal/password/reset/",
    "/portal/password/reset/confirm/",
    "/portal/profile/email/confirm/",
    "/portal/mfa/",
    "/portal/mfa/setup/",
    "/portal/mfa/qr/",
}


class PortalMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response: HttpResponse
        if not request.path.startswith("/portal/"):
            return self.get_response(request)
        if request.path not in PUBLIC_ROUTES:
            try:
                context = request_context(request)
                session = PortalSession.objects.get(id=context.session_id)
                if session.recovery_only and request.path != "/portal/logout/":
                    response = redirect("portal:mfa-setup")
                else:
                    # Ordinary navigation and an explicit POST count as activity; polling does not.
                    if request.path != "/portal/session-status/" and (
                        request.method == "POST"
                        or request.headers.get("Sec-Fetch-Mode") == "navigate"
                    ):
                        touch_session(context)
                    response = self.get_response(request)
            except PermissionDenied:
                end_session(request)
                response = redirect("portal:login")
        else:
            response = self.get_response(request)
        if response.status_code >= 500:
            response = render(
                request,
                "identity/error.html",
                {
                    "title": "No fue posible completar la operación",
                    "public_url": settings.PORTAL_PUBLIC_URL,
                    "message": (
                        "Intente nuevamente. Si el problema continúa, comunique únicamente la "
                        "referencia de correlación al responsable."
                    ),
                },
                status=response.status_code,
            )
        elif response.status_code == 403:
            response = render(
                request,
                "identity/error.html",
                {
                    "title": "Operación no autorizada",
                    "public_url": settings.PORTAL_PUBLIC_URL,
                    "message": (
                        "Revise sus permisos y vigencias. Las operaciones sensibles también "
                        "requieren confirmar su identidad recientemente."
                    ),
                },
                status=403,
            )
        response["Cache-Control"] = "no-store, private"
        response["Pragma"] = "no-cache"
        response["Referrer-Policy"] = "no-referrer"
        if (
            request.GET.get("native") == "1"
            and request.resolver_match
            and request.resolver_match.view_name in {"documents:export", "documents:export-all"}
        ):
            # The explicit no-JS export page has no secrets in its URL. Same-origin
            # referrers let native POST supply Origin without relaxing CSRF checks.
            response["Referrer-Policy"] = "same-origin"
        response["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        return response
