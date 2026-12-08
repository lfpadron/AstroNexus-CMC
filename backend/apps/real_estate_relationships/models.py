"""Institutional registry independent of accounts and physical access control."""

from django.conf import settings
from django.db import models
from django.db.models.functions import Upper
from django.utils import timezone

from apps.identity.models import Record, interval_constraint

POWERS = (
    "VIEW_OWNERSHIP_RELATIONSHIPS",
    "VIEW_REPRESENTED_OFFICES",
    "TICKET_CREATE",
    "TICKET_RESPOND",
    "TICKET_REBOUND",
    "TICKET_ACCEPT",
    "TICKET_CANCEL",
    "DOCUMENT_VIEW",
)
OCCUPANCY_TYPES = ("OWNER_OCCUPANT", "TENANT", "AUTHORIZED_OCCUPANT")
COMMITTEE_POSITIONS = ("PRESIDENT", "SECRETARY", "TREASURER", "MEMBER")
IMPORT_MODES = (
    "persons",
    "legal_entities",
    "ownership",
    "representatives",
    "occupants",
    "integral",
)


class RegistryRecord(Record):
    institution = models.ForeignKey("real_estate.Institution", on_delete=models.PROTECT)
    reference = models.CharField(max_length=40)
    is_active = models.BooleanField(default=True)

    class Meta(Record.Meta):
        abstract = True
        constraints = [
            models.UniqueConstraint(
                Upper("reference"), "institution", name="%(class)s_reference_unique"
            ),
        ]
        ordering = ["reference", "id"]


class PersonRecord(RegistryRecord):
    profile = models.ForeignKey("identity.PersonProfile", on_delete=models.PROTECT)
    email = models.EmailField(blank=True)

    class Meta(RegistryRecord.Meta):
        db_table = "registry_personrecord"
        constraints = RegistryRecord.Meta.constraints + [
            models.UniqueConstraint(
                fields=["institution", "profile"], name="registry_person_profile_unique"
            ),
        ]


class LegalEntity(RegistryRecord):
    legal_name = models.CharField(max_length=200)
    trade_name = models.CharField(max_length=200, blank=True)
    tax_identifier = models.CharField(max_length=12, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=32, blank=True)

    class Meta(RegistryRecord.Meta):
        db_table = "registry_legalentity"


class Relationship(RegistryRecord):
    starts_at = models.DateTimeField(default=timezone.now)
    ends_at = models.DateTimeField(null=True, blank=True)
    administrative_reference = models.CharField(max_length=120, blank=True)
    reason = models.CharField(max_length=500)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta(RegistryRecord.Meta):
        abstract = True
        constraints = RegistryRecord.Meta.constraints + [
            interval_constraint("%(class)s_interval"),
        ]

    @property
    def period_state(self) -> str:
        if not self.is_active:
            return "CANCELLED"
        now = timezone.now()
        if self.starts_at > now:
            return "SCHEDULED"
        return "ENDED" if self.ends_at and now >= self.ends_at else "CURRENT"


class OfficeOwnership(Relationship):
    office = models.ForeignKey("real_estate.Office", on_delete=models.PROTECT)
    person = models.ForeignKey(PersonRecord, null=True, blank=True, on_delete=models.PROTECT)
    legal_entity = models.ForeignKey(LegalEntity, null=True, blank=True, on_delete=models.PROTECT)
    percentage = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)

    class Meta(Relationship.Meta):
        db_table = "registry_officeownership"
        constraints = Relationship.Meta.constraints + [
            models.CheckConstraint(
                condition=(
                    models.Q(person__isnull=False, legal_entity__isnull=True)
                    | models.Q(person__isnull=True, legal_entity__isnull=False)
                ),
                name="registry_ownership_one_owner",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(percentage__isnull=True)
                    | models.Q(percentage__gt=0, percentage__lte=100)
                ),
                name="registry_ownership_percentage",
            ),
        ]
        indexes = [models.Index(fields=["institution", "office", "starts_at"])]


class LegalRepresentation(Relationship):
    legal_entity = models.ForeignKey(LegalEntity, on_delete=models.PROTECT)
    person = models.ForeignKey(PersonRecord, on_delete=models.PROTECT)
    scope_kind = models.CharField(
        max_length=8,
        choices=[("ALL", "Todos los consultorios propios"), ("SELECTED", "Selección explícita")],
    )

    class Meta(Relationship.Meta):
        db_table = "registry_legalrepresentation"
        constraints = Relationship.Meta.constraints + [
            models.CheckConstraint(
                condition=models.Q(scope_kind__in=["ALL", "SELECTED"]), name="registry_rep_scope"
            ),
        ]


class RepresentationPower(Record):
    representation = models.ForeignKey(
        LegalRepresentation, on_delete=models.PROTECT, related_name="powers"
    )
    code = models.CharField(max_length=32, choices=[(p, p) for p in POWERS])
    is_active = models.BooleanField(default=True)

    class Meta(Record.Meta):
        db_table = "registry_representationpower"
        constraints = [
            models.UniqueConstraint(
                fields=["representation", "code"], name="registry_power_unique"
            ),
            models.CheckConstraint(
                condition=models.Q(code__in=POWERS), name="registry_power_allowed"
            ),
        ]


class RepresentationOffice(Record):
    representation = models.ForeignKey(
        LegalRepresentation, on_delete=models.PROTECT, related_name="selected_offices"
    )
    office = models.ForeignKey("real_estate.Office", on_delete=models.PROTECT)
    is_active = models.BooleanField(default=True)

    class Meta(Record.Meta):
        db_table = "registry_representationoffice"
        constraints = [
            models.UniqueConstraint(
                fields=["representation", "office"], name="registry_rep_office_unique"
            ),
        ]


class OfficeAssignment(Relationship):
    office = models.ForeignKey("real_estate.Office", on_delete=models.PROTECT)
    person = models.ForeignKey(PersonRecord, on_delete=models.PROTECT)
    occupancy_type = models.CharField(max_length=20, choices=[(p, p) for p in OCCUPANCY_TYPES])

    class Meta(Relationship.Meta):
        db_table = "registry_officeassignment"
        constraints = Relationship.Meta.constraints + [
            models.CheckConstraint(
                condition=models.Q(occupancy_type__in=OCCUPANCY_TYPES),
                name="registry_occupancy_type",
            ),
        ]
        indexes = [models.Index(fields=["institution", "office", "starts_at"])]


class CommitteeAppointment(Relationship):
    membership = models.ForeignKey("identity.InstitutionMembership", on_delete=models.PROTECT)
    position = models.CharField(max_length=12, choices=[(p, p) for p in COMMITTEE_POSITIONS])

    class Meta(Relationship.Meta):
        db_table = "registry_committeeappointment"
        constraints = Relationship.Meta.constraints + [
            models.CheckConstraint(
                condition=models.Q(position__in=COMMITTEE_POSITIONS),
                name="registry_committee_position",
            ),
        ]


class DirectoryVisibilityPreference(Record):
    membership = models.OneToOneField("identity.InstitutionMembership", on_delete=models.PROTECT)
    professional_name = models.BooleanField(default=False)
    email = models.BooleanField(default=False)
    phone = models.BooleanField(default=False)
    description = models.BooleanField(default=False)
    specialties = models.BooleanField(default=False)
    offices = models.BooleanField(default=False)

    class Meta(Record.Meta):
        db_table = "registry_directoryvisibilitypreference"


class RegistryImportReview(Record):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    institution = models.ForeignKey("real_estate.Institution", on_delete=models.PROTECT)
    building = models.ForeignKey(
        "real_estate.Building", null=True, blank=True, on_delete=models.PROTECT
    )
    mode = models.CharField(max_length=16, choices=[(p, p) for p in IMPORT_MODES])
    file_hash = models.CharField(max_length=64)
    plan = models.JSONField()
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    purged_at = models.DateTimeField(null=True, blank=True)

    class Meta(Record.Meta):
        db_table = "registry_registryimportreview"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(mode__in=IMPORT_MODES), name="registry_import_mode"
            ),
        ]


class RelationshipRevision(Record):
    institution = models.ForeignKey("real_estate.Institution", on_delete=models.PROTECT)
    ownership = models.ForeignKey(OfficeOwnership, null=True, blank=True, on_delete=models.PROTECT)
    representation = models.ForeignKey(
        LegalRepresentation, null=True, blank=True, on_delete=models.PROTECT
    )
    occupancy = models.ForeignKey(OfficeAssignment, null=True, blank=True, on_delete=models.PROTECT)
    committee = models.ForeignKey(
        CommitteeAppointment, null=True, blank=True, on_delete=models.PROTECT
    )
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reason = models.CharField(max_length=500)
    before = models.JSONField(default=dict)
    after = models.JSONField()

    class Meta(Record.Meta):
        db_table = "registry_relationshiprevision"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        ownership__isnull=False,
                        representation__isnull=True,
                        occupancy__isnull=True,
                        committee__isnull=True,
                    )
                    | models.Q(
                        ownership__isnull=True,
                        representation__isnull=False,
                        occupancy__isnull=True,
                        committee__isnull=True,
                    )
                    | models.Q(
                        ownership__isnull=True,
                        representation__isnull=True,
                        occupancy__isnull=False,
                        committee__isnull=True,
                    )
                    | models.Q(
                        ownership__isnull=True,
                        representation__isnull=True,
                        occupancy__isnull=True,
                        committee__isnull=False,
                    )
                ),
                name="registry_revision_one_relationship",
            )
        ]
