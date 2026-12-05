from typing import Any

from django.core.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from .authorization import request_context, require_permission


class CatalogPermission(BasePermission):
    def has_permission(self, request: Request, view: Any) -> bool:
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            return False
        try:
            context = request_context(request._request)
            require_permission(context, "real_estate.view", collection=True)
        except PermissionDenied:
            return False
        return True
