"""Read-only endpoints with explicit permissions and fresh relationship scope."""

from typing import Any
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.urls import path
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.identity.authorization import authorized, request_context, require_permission

from .authorization import OfficeAccess, protected_office, resolve_offices


class RelationshipPermission(BasePermission):
    def has_permission(self, request: Request, view: Any) -> bool:
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            return False
        try:
            require_permission(
                request_context(request._request), "office_relationship.view_self", collection=True
            )
        except PermissionDenied:
            return False
        return True


def contract(access: OfficeAccess) -> dict[str, Any]:
    return {
        "id": str(access.office.id),
        "identifier": access.office.identifier,
        "description": access.office.description,
        "building_id": str(access.office.building_id),
        "building": access.office.building.name,
        "floor_id": str(access.office.floor_id),
        "floor": access.office.floor.name,
        "available": access.available,
        "reasons": [
            {
                "type": reason.kind,
                "relationship_id": str(reason.relationship_id),
                "starts_at": reason.starts_at.isoformat(),
                "ends_at": reason.ends_at.isoformat() if reason.ends_at else None,
                "legal_entity_id": str(reason.legal_entity_id) if reason.legal_entity_id else None,
                "legal_name": reason.legal_name,
            }
            for reason in access.reasons
        ],
    }


class MyOffices(APIView):
    permission_classes = [RelationshipPermission]
    authentication_classes = [SessionAuthentication]

    def get(self, request: Request, identifier: UUID | None = None) -> Response:
        if request.query_params:
            raise ValidationError(
                "Esta consulta usa únicamente la identidad y el ámbito de la sesión."
            )
        context = request_context(request._request)
        if identifier:
            with protected_office(context, identifier) as access:
                data: Any = contract(access)
        else:
            with authorized(context, "office_relationship.view_self", collection=True):
                data = {"results": [contract(access) for access in resolve_offices(context)]}
                data["count"] = len(data["results"])
        response = Response(data)
        response["Cache-Control"] = "no-store, private"
        response["Referrer-Policy"] = "no-referrer"
        return response


urlpatterns = [
    path("my-offices/", MyOffices.as_view()),
    path("my-offices/<uuid:identifier>/", MyOffices.as_view()),
]
