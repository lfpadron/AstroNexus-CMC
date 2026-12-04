import uuid
from collections.abc import Callable
from contextvars import ContextVar

from django.http import HttpRequest, HttpResponse

correlation_id: ContextVar[str] = ContextVar("correlation_id", default="")


class CorrelationMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        # Server-generated: untrusted headers cannot inject log content or reuse identifiers.
        value = str(uuid.uuid4())
        token = correlation_id.set(value)
        try:
            response = self.get_response(request)
            response["X-Correlation-ID"] = value
            return response
        finally:
            correlation_id.reset(token)
