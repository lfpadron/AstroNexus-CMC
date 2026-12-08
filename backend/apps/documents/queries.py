"""Ordinary visibility has no fallback to superseded or revoked versions."""

from datetime import datetime
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db.models import OuterRef, QuerySet, Subquery
from django.utils import timezone

from apps.identity.authorization import AccessContext, require_permission

from .audiences import match_context, subject_for
from .models import DocumentVersion


def state(version: DocumentVersion, *, at: datetime | None = None) -> str:
    now = at or timezone.now()
    if hasattr(version, "restriction"):
        return "RESTRICTED"
    if version.events.filter(kind="REVOKED").exists():
        return "REVOKED"
    if version.valid_from > now:
        return "SCHEDULED"
    newest = (
        DocumentVersion.objects.filter(document=version.document, valid_from__lte=now)
        .order_by("-number")
        .values_list("id", flat=True)
        .first()
    )
    if newest != version.id:
        return "SUPERSEDED"
    if version.valid_until and now >= version.valid_until:
        return "EXPIRED"
    return "PUBLISHED"


def visible_versions(
    context: AccessContext,
    *,
    history: bool = False,
    permission: str = "document.view",
    version_id: UUID | None = None,
) -> QuerySet[DocumentVersion]:
    require_permission(context, permission, collection=True, recent=False)
    if history:
        require_permission(context, "document.history", collection=True, recent=False)
    now = timezone.now()
    query = DocumentVersion.objects.filter(
        institution_id=context.institution_id, restriction__isnull=True, valid_from__lte=now
    ).select_related("document__category", "policy", "audience", "reading")
    if version_id is not None:
        query = query.filter(id=version_id)
    if history:
        query = query.filter(policy__configuration__history_allowed=True)
    else:
        latest = (
            DocumentVersion.objects.filter(document_id=OuterRef("document_id"), valid_from__lte=now)
            .order_by("-number")
            .values("id")[:1]
        )
        query = (
            query.filter(id=Subquery(latest))
            .exclude(events__kind="REVOKED")
            .exclude(valid_until__lte=now)
        )
    # Eligibility precedes SQL search, counts, pagination, facets and snippets.
    subject = subject_for(context.actor_id, context.institution_id, permission=permission)
    allowed_ids = [
        item.id for item in query if subject and subject.match(item.audience.groups).allowed
    ]
    return query.filter(id__in=allowed_ids).distinct().order_by("-published_at", "-number", "id")


def require_version(
    context: AccessContext,
    identifier: UUID,
    *,
    history: bool = False,
    permission: str = "document.view",
) -> DocumentVersion:
    version = visible_versions(
        context, history=history, permission=permission, version_id=identifier
    ).first()
    if not version:
        raise PermissionDenied("El documento no está disponible en su audiencia y ámbito vigentes.")
    match_context(context, version.audience.groups, permission=permission)
    return version
