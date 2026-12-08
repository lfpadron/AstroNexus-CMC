"""Document identities and append-only publication, reading and institutional facts."""

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models

from apps.identity.models import Record

MODALITIES = ("VERSIONED", "PERIODIC", "INDIVIDUAL")
DRAFT_STATES = ("DRAFT", "IN_REVIEW", "APPROVED", "SCHEDULED", "PUBLISHED", "DISCARDED")
LIFECYCLE_KINDS = (
    "DRAFT_CREATED",
    "DRAFT_EDITED",
    "SUBMITTED",
    "WITHDRAWN",
    "APPROVED",
    "REJECTED",
    "SCHEDULED",
    "SCHEDULE_CANCELLED",
    "PUBLISHED",
    "SUPERSEDED",
    "REVOKED",
    "RESTRICTED",
    "DISCARDED",
)


def allowed(field: str, values: tuple[str, ...], name: str) -> models.CheckConstraint:
    return models.CheckConstraint(condition=models.Q(**{field + "__in": values}), name=name)


class InstitutionalRecord(Record):
    institution = models.ForeignKey("real_estate.Institution", on_delete=models.PROTECT)

    class Meta(Record.Meta):
        abstract = True


class DocumentCategory(InstitutionalRecord):
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=120)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    current_policy = models.ForeignKey(
        "DocumentCategoryPolicy", null=True, on_delete=models.PROTECT, related_name="current_for"
    )

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="doc_category_code")
        ]
        ordering = ["order", "name", "id"]


class DocumentCategoryPolicy(InstitutionalRecord):
    category = models.ForeignKey(
        DocumentCategory, on_delete=models.PROTECT, related_name="policies"
    )
    number = models.PositiveIntegerField()
    configuration = models.JSONField()
    content_hash = models.CharField(max_length=64)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.UniqueConstraint(fields=["category", "number"], name="doc_policy_number"),
            models.CheckConstraint(condition=models.Q(number__gt=0), name="doc_policy_positive"),
        ]


class Document(InstitutionalRecord):
    identifier = models.CharField(max_length=40)
    category = models.ForeignKey(DocumentCategory, on_delete=models.PROTECT)
    modality = models.CharField(max_length=12)
    series = models.CharField(max_length=80, default="GENERAL")
    period_kind = models.CharField(max_length=8, blank=True)
    period_start = models.DateField(null=True)
    period_end = models.DateField(null=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.UniqueConstraint(fields=["institution", "identifier"], name="doc_identifier"),
            allowed("modality", MODALITIES, "doc_modality"),
            allowed("period_kind", ("", "MONTH", "QUARTER", "YEAR", "RANGE"), "doc_period_kind"),
            models.CheckConstraint(
                condition=models.Q(
                    period_start__isnull=True, period_end__isnull=True, period_kind=""
                )
                | (
                    models.Q(period_start__isnull=False, period_end__gte=models.F("period_start"))
                    & ~models.Q(period_kind="")
                ),
                name="doc_period_interval",
            ),
            models.UniqueConstraint(
                fields=["category", "series", "period_kind", "period_start", "period_end"],
                condition=models.Q(modality="PERIODIC"),
                name="doc_periodic_unit",
            ),
        ]


class DocumentDraft(InstitutionalRecord):
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name="drafts")
    preparer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    revision_number = models.PositiveIntegerField(default=0)
    state = models.CharField(max_length=12, default="DRAFT")
    scheduled_at = models.DateTimeField(null=True)
    scheduled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.PROTECT,
        related_name="scheduled_document_drafts",
    )

    class Meta(InstitutionalRecord.Meta):
        constraints = [allowed("state", DRAFT_STATES, "doc_draft_state")]


class DocumentDraftRevision(InstitutionalRecord):
    draft = models.ForeignKey(DocumentDraft, on_delete=models.PROTECT, related_name="revisions")
    number = models.PositiveIntegerField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    policy = models.ForeignKey(DocumentCategoryPolicy, on_delete=models.PROTECT)
    payload = models.JSONField()
    content_hash = models.CharField(max_length=64)

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.UniqueConstraint(fields=["draft", "number"], name="doc_revision_number"),
            models.CheckConstraint(condition=models.Q(number__gt=0), name="doc_revision_positive"),
        ]


class DocumentFile(InstitutionalRecord):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    draft = models.ForeignKey(DocumentDraft, on_delete=models.PROTECT)
    original_name = models.CharField(max_length=150)
    media_type = models.CharField(max_length=100)
    byte_count = models.PositiveIntegerField()
    content_hash = models.CharField(max_length=64)
    scan = models.ForeignKey("file_security.FileScanResult", on_delete=models.PROTECT)
    validation_state = models.CharField(max_length=12)
    diagnostic = models.CharField(max_length=40)
    extracted_text = models.TextField(blank=True)
    extraction_state = models.CharField(max_length=12, default="DISABLED")
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True)

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            allowed("validation_state", ("ACCEPTED", "REJECTED"), "doc_file_validation"),
            allowed(
                "extraction_state",
                ("DISABLED", "EXTRACTED", "NO_TEXT", "FAILED"),
                "doc_extraction_state",
            ),
            models.CheckConstraint(
                condition=models.Q(byte_count__lte=26214400), name="doc_file_size"
            ),
        ]


class DocumentApproval(InstitutionalRecord):
    revision = models.OneToOneField(DocumentDraftRevision, on_delete=models.PROTECT)
    approver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    submitter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submitted_document_approvals",
    )
    content_hash = models.CharField(max_length=64)


class DocumentVersion(InstitutionalRecord):
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name="versions")
    number = models.PositiveIntegerField()
    revision = models.OneToOneField(DocumentDraftRevision, on_delete=models.PROTECT)
    previous = models.OneToOneField(
        "self", null=True, on_delete=models.PROTECT, related_name="successor"
    )
    title = models.CharField(max_length=200)
    description = models.CharField(max_length=2000, blank=True)
    document_date = models.DateField(null=True)
    published_at = models.DateTimeField()
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField(null=True)
    publisher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    approval = models.OneToOneField(DocumentApproval, null=True, on_delete=models.PROTECT)
    policy = models.ForeignKey(DocumentCategoryPolicy, on_delete=models.PROTECT)

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.UniqueConstraint(fields=["document", "number"], name="doc_version_number"),
            models.CheckConstraint(condition=models.Q(number__gt=0), name="doc_version_positive"),
            models.CheckConstraint(
                condition=models.Q(valid_until__isnull=True)
                | models.Q(valid_until__gt=models.F("valid_from")),
                name="doc_version_interval",
            ),
        ]
        indexes = [models.Index(fields=["institution", "valid_from", "published_at"])]


class DocumentVersionFile(InstitutionalRecord):
    version = models.ForeignKey(DocumentVersion, on_delete=models.PROTECT, related_name="files")
    file = models.OneToOneField(DocumentFile, on_delete=models.PROTECT)


class DocumentAudience(InstitutionalRecord):
    version = models.OneToOneField(
        DocumentVersion, on_delete=models.PROTECT, related_name="audience"
    )
    groups = models.JSONField()


class DocumentReadingRequirement(InstitutionalRecord):
    version = models.OneToOneField(
        DocumentVersion, on_delete=models.PROTECT, related_name="reading"
    )
    track = models.BooleanField()
    acknowledge = models.BooleanField()

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.CheckConstraint(
                condition=models.Q(acknowledge=False) | models.Q(track=True),
                name="doc_ack_requires_track",
            )
        ]


class DocumentLifecycleEvent(InstitutionalRecord):
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name="events")
    draft = models.ForeignKey(DocumentDraft, null=True, on_delete=models.PROTECT)
    version = models.ForeignKey(
        DocumentVersion, null=True, on_delete=models.PROTECT, related_name="events"
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=24)
    reason = models.CharField(max_length=500, blank=True)
    revision_number = models.PositiveIntegerField(default=0)

    class Meta(InstitutionalRecord.Meta):
        constraints = [allowed("kind", LIFECYCLE_KINDS, "doc_lifecycle_kind")]
        indexes = [models.Index(fields=["document", "kind", "created_at"])]


class DocumentRestriction(InstitutionalRecord):
    version = models.OneToOneField(
        DocumentVersion, on_delete=models.PROTECT, related_name="restriction"
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reason = models.CharField(max_length=500)


class DocumentAccessEvent(InstitutionalRecord):
    version = models.ForeignKey(
        DocumentVersion, on_delete=models.PROTECT, related_name="access_events"
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    file = models.ForeignKey(DocumentFile, on_delete=models.PROTECT)
    kind = models.CharField(max_length=24)

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            allowed("kind", ("DOCUMENT_ACCESSED", "DOCUMENT_DOWNLOADED"), "doc_access_kind")
        ]
        indexes = [models.Index(fields=["version", "actor", "created_at"])]


class DocumentAcknowledgement(InstitutionalRecord):
    version = models.ForeignKey(
        DocumentVersion, on_delete=models.PROTECT, related_name="acknowledgements"
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    prior_access = models.ForeignKey(DocumentAccessEvent, on_delete=models.PROTECT)

    class Meta(InstitutionalRecord.Meta):
        constraints = [models.UniqueConstraint(fields=["version", "actor"], name="doc_ack_once")]


class DocumentAccessOfficeSnapshot(InstitutionalRecord):
    access = models.ForeignKey(
        DocumentAccessEvent, null=True, on_delete=models.PROTECT, related_name="offices"
    )
    acknowledgement = models.ForeignKey(
        DocumentAcknowledgement, null=True, on_delete=models.PROTECT, related_name="offices"
    )
    office = models.ForeignKey("real_estate.Office", on_delete=models.PROTECT)
    office_code = models.CharField(max_length=40)
    building_id_snapshot = models.UUIDField()
    floor_id_snapshot = models.UUIDField(null=True)
    relationship_id = models.UUIDField()
    relationship_kind = models.CharField(max_length=24)
    represented_entity_id = models.UUIDField(null=True)
    provided_access = models.BooleanField()

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.CheckConstraint(
                condition=models.Q(access__isnull=False, acknowledgement__isnull=True)
                | models.Q(access__isnull=True, acknowledgement__isnull=False),
                name="doc_snapshot_one_event",
            )
        ]


class DocumentRecipientSnapshot(InstitutionalRecord):
    version = models.ForeignKey(
        DocumentVersion, on_delete=models.PROTECT, related_name="recipients"
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    person = models.ForeignKey(
        "real_estate_relationships.PersonRecord", null=True, on_delete=models.PROTECT
    )
    kind = models.CharField(max_length=12)

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            allowed("kind", ("ORIGINAL", "LATER", "NO_ACCOUNT"), "doc_recipient_kind"),
            models.UniqueConstraint(
                fields=["version", "user"],
                condition=models.Q(user__isnull=False),
                name="doc_recipient_user",
            ),
            models.UniqueConstraint(
                fields=["version", "person"],
                condition=models.Q(user__isnull=True),
                name="doc_recipient_no_account",
            ),
            models.CheckConstraint(
                condition=models.Q(user__isnull=False) | models.Q(person__isnull=False),
                name="doc_recipient_identity",
            ),
        ]


class DocumentSearchProjection(InstitutionalRecord):
    version = models.OneToOneField(
        DocumentVersion, on_delete=models.PROTECT, related_name="search_projection"
    )
    metadata_text = models.TextField()
    content_text = models.TextField(blank=True)
    source_hash = models.CharField(max_length=64)
    extraction_state = models.CharField(max_length=12)
    vector = SearchVectorField(null=True)

    class Meta(InstitutionalRecord.Meta):
        indexes = [GinIndex(fields=["vector"])]
