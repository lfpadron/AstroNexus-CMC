"""Local PostgreSQL Spanish full-text search over authorized publication projections."""

import unicodedata
from typing import Any
from uuid import UUID

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.core.exceptions import ValidationError
from django.db.models import QuerySet

from apps.identity.authorization import AccessContext, identity_transaction

from .models import DocumentSearchProjection, DocumentVersion
from .queries import visible_versions
from .validation import digest


def normalized(value: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFKD", value) if not unicodedata.combining(char)
    ).lower()


def rebuild_version(version: DocumentVersion) -> DocumentSearchProjection:
    files = list(version.files.select_related("file"))
    metadata = " ".join(
        str(value or "")
        for value in (
            version.title,
            version.description,
            version.document.identifier,
            version.document.category.name,
            version.document.period_kind,
            version.document.period_start,
            version.document.period_end,
            version.document_date,
            version.published_at.date(),
        )
    )
    content = (
        "\n".join(link.file.extracted_text for link in files)[:500000]
        if version.policy.configuration["text_search"]
        else ""
    )
    extraction = (
        "EXTRACTED"
        if content.strip()
        else "FAILED"
        if any(link.file.extraction_state == "FAILED" for link in files)
        else "NO_TEXT"
        if version.policy.configuration["text_search"]
        else "DISABLED"
    )
    projection, _ = DocumentSearchProjection.objects.update_or_create(
        version=version,
        defaults={
            "institution_id": version.institution_id,
            "metadata_text": normalized(metadata),
            "content_text": normalized(content),
            "source_hash": digest(sorted(link.file.content_hash for link in files)),
            "extraction_state": extraction,
        },
    )
    DocumentSearchProjection.objects.filter(id=projection.id).update(
        vector=SearchVector("metadata_text", config="spanish", weight="A")
        + SearchVector("content_text", config="spanish", weight="B")
    )
    return projection


def search(
    context: AccessContext,
    term: str,
    *,
    history: bool = False,
    category: str = "",
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        return search_locked(
            context, term, history=history, category=category, page=page, page_size=page_size
        )


def search_locked(
    context: AccessContext,
    term: str,
    *,
    history: bool = False,
    category: str = "",
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    if len(term) > 120 or not 1 <= page <= 10000 or not 1 <= page_size <= 100:
        raise ValidationError("Revise la búsqueda y la paginación.")
    versions = visible_versions(context, history=history)
    if category:
        try:
            versions = versions.filter(document__category_id=UUID(category))
        except ValueError as exc:
            raise ValidationError("La categoría no es válida.") from exc
    query: QuerySet[DocumentSearchProjection] = DocumentSearchProjection.objects.filter(
        version__in=versions
    ).select_related("version__document__category")
    if term.strip():
        needle = SearchQuery(normalized(term.strip()), config="spanish", search_type="plain")
        query = (
            query.filter(vector=needle)
            .annotate(rank=SearchRank("vector", needle))
            .order_by("-rank", "version_id")
        )
    else:
        query = query.order_by("-version__published_at", "version_id")
    count = query.count()
    rows = []
    for item in query[(page - 1) * page_size : page * page_size]:
        snippet = ""
        if term.strip() and item.content_text:
            words = normalized(term).split()
            offset = min(
                (item.content_text.find(word) for word in words if word in item.content_text),
                default=0,
            )
            snippet = item.content_text[max(0, offset - 40) : offset + 160]
        rows.append(
            {"version": item.version, "snippet": snippet, "extraction": item.extraction_state}
        )
    return {"count": count, "page": page, "page_size": page_size, "rows": rows}
