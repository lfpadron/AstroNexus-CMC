"""Immutable observations about exact scanned bytes, never a promise of safety."""

from django.conf import settings
from django.db import models

from apps.identity.models import Record

RESULTS = [
    "CLEAN",
    "INFECTED",
    "ERROR",
    "TIMEOUT",
    "UNAVAILABLE",
    "SIGNATURES_STALE",
    "UNSUPPORTED",
]


class FileScanResult(Record):
    institution = models.ForeignKey("real_estate.Institution", on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    operation_id = models.UUIDField()
    content_hash = models.CharField(max_length=64)
    byte_count = models.PositiveIntegerField()
    engine = models.CharField(max_length=24)
    engine_version = models.CharField(max_length=64, blank=True)
    signature_version = models.CharField(max_length=64, blank=True)
    signatures_at = models.DateTimeField(null=True)
    scanned_at = models.DateTimeField()
    result = models.CharField(max_length=24, choices=[(x, x) for x in RESULTS])
    duration_ms = models.PositiveIntegerField()
    diagnostic = models.CharField(max_length=40)
    synthetic_only = models.BooleanField(default=False)

    class Meta(Record.Meta):
        constraints = [
            models.CheckConstraint(
                condition=models.Q(result__in=RESULTS), name="file_scan_result_allowed"
            ),
            models.CheckConstraint(
                condition=models.Q(content_hash__regex=r"^[0-9a-f]{64}$"),
                name="file_scan_hash_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(byte_count__lte=26214400), name="file_scan_size_limit"
            ),
        ]
        indexes = [models.Index(fields=["institution", "content_hash", "scanned_at"])]


class TicketFileScan(Record):
    institution = models.ForeignKey("real_estate.Institution", on_delete=models.PROTECT)
    upload = models.OneToOneField(
        "tickets.StagedAttachment", on_delete=models.PROTECT, related_name="scan_binding"
    )
    original_scan = models.ForeignKey(
        FileScanResult, on_delete=models.PROTECT, related_name="ticket_original_bindings"
    )
    sanitized_scan = models.ForeignKey(
        FileScanResult, on_delete=models.PROTECT, related_name="ticket_sanitized_bindings"
    )
