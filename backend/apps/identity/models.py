"""Identity, institutional relationships and protected authentication state."""

import uuid
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower, Trim
from django.utils import timezone


class Record(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        default_permissions = ()

    def __str__(self) -> str:
        return str(self.pk)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise ValidationError("Se conserva el historial; utilice revocación o inactivación.")


def interval_constraint(name: str) -> models.CheckConstraint:
    return models.CheckConstraint(
        condition=models.Q(ends_at__isnull=True) | models.Q(ends_at__gt=models.F("starts_at")),
        name=name,
    )


class Period(Record):
    starts_at = models.DateTimeField(default=timezone.now)
    ends_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta(Record.Meta):
        abstract = True


class PersonProfile(Record):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="profile",
        null=True,
        blank=True,
    )
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=150)
    primary_phone = models.CharField(max_length=32, blank=True)


class ContactMethod(Record):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="contacts"
    )
    kind = models.CharField(max_length=8, choices=[("email", "Correo"), ("phone", "Teléfono")])
    value = models.CharField(max_length=254)
    label = models.CharField(max_length=80, blank=True)
    is_active = models.BooleanField(default=True)
    notification_authorized = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta(Record.Meta):
        constraints = [
            models.CheckConstraint(
                condition=models.Q(kind__in=["email", "phone"]), name="identity_contact_kind"
            )
        ]


class InstitutionMembership(Period):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="memberships"
    )
    institution = models.ForeignKey(
        "real_estate.Institution", on_delete=models.PROTECT, related_name="memberships"
    )

    class Meta(Period.Meta):
        constraints = [
            interval_constraint("identity_membership_interval"),
            models.UniqueConstraint(
                fields=["user", "institution"], name="identity_membership_unique"
            ),
        ]


class Permission(Record):
    code = models.CharField(max_length=80, unique=True)
    label = models.CharField(max_length=160)


class Role(Record):
    code = models.CharField(max_length=32, unique=True)
    label = models.CharField(max_length=120)
    permissions: models.ManyToManyField[Permission, RolePermission] = models.ManyToManyField(
        Permission, through="RolePermission", related_name="roles"
    )


class RolePermission(Record):
    role = models.ForeignKey(Role, on_delete=models.PROTECT)
    permission = models.ForeignKey(Permission, on_delete=models.PROTECT)
    is_active = models.BooleanField(default=True)

    class Meta(Record.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["role", "permission"], name="identity_role_permission_unique"
            )
        ]


class RoleAssignment(Period):
    membership = models.ForeignKey(
        InstitutionMembership, on_delete=models.PROTECT, related_name="role_assignments"
    )
    role = models.ForeignKey(Role, on_delete=models.PROTECT)
    scope_type = models.CharField(
        max_length=16,
        default="institution",
        choices=[
            ("institution", "Institución"),
            ("building", "Edificio"),
            ("service_area", "Área"),
        ],
    )
    scope_id = models.UUIDField(null=True, blank=True)
    authorized_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)

    class Meta(Period.Meta):
        constraints = [
            interval_constraint("identity_assignment_interval"),
            models.CheckConstraint(
                condition=(
                    models.Q(scope_type="institution", scope_id__isnull=True)
                    | models.Q(scope_type__in=["building", "service_area"], scope_id__isnull=False)
                ),
                name="identity_assignment_scope",
            ),
        ]


class InstitutionalCatalog(Record):
    institution = models.ForeignKey("real_estate.Institution", on_delete=models.PROTECT)
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=500, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta(Record.Meta):
        abstract = True
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(
                Lower(Trim("code")), "institution", name="%(app_label)s_%(class)s_code_unique"
            )
        ]


class Company(InstitutionalCatalog):
    pass


class ServiceArea(InstitutionalCatalog):
    sort_order = models.PositiveIntegerField(default=0)


class Specialty(InstitutionalCatalog):
    pass


class StaffAssignment(Period):
    membership = models.ForeignKey(
        InstitutionMembership, on_delete=models.PROTECT, related_name="staff_assignments"
    )
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    service_area = models.ForeignKey(
        ServiceArea, on_delete=models.PROTECT, related_name="staff_assignments"
    )
    is_manager = models.BooleanField(default=False)

    class Meta(Period.Meta):
        constraints = [interval_constraint("identity_staff_interval")]


class ProfessionalProfile(Record):
    membership = models.OneToOneField(
        InstitutionMembership,
        on_delete=models.PROTECT,
        related_name="professional_profile",
        null=True,
        blank=True,
    )
    person_record = models.OneToOneField(
        "real_estate_relationships.PersonRecord",
        on_delete=models.PROTECT,
        related_name="professional_profile",
        null=True,
        blank=True,
    )
    is_doctor = models.BooleanField(default=False)
    is_owner = models.BooleanField(default=False)
    primary_specialty = models.ForeignKey(
        Specialty, null=True, blank=True, on_delete=models.PROTECT
    )
    additional_specialties: models.ManyToManyField[Specialty, ProfessionalSpecialty] = (
        models.ManyToManyField(
            Specialty, through="ProfessionalSpecialty", related_name="additional_profiles"
        )
    )

    class Meta(Record.Meta):
        constraints = [
            models.CheckConstraint(
                condition=models.Q(membership__isnull=False)
                | models.Q(person_record__isnull=False),
                name="identity_professional_person_required",
            )
        ]


class ProfessionalSpecialty(Record):
    profile = models.ForeignKey(ProfessionalProfile, on_delete=models.PROTECT)
    specialty = models.ForeignKey(Specialty, on_delete=models.PROTECT)
    is_active = models.BooleanField(default=True)

    class Meta(Record.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["profile", "specialty"], name="identity_professional_specialty_unique"
            )
        ]


class Invitation(Record):
    membership = models.ForeignKey(
        InstitutionMembership, on_delete=models.PROTECT, related_name="invitations"
    )
    recipient_email = models.EmailField()
    token_digest = models.CharField(max_length=64, unique=True)
    role_codes = models.JSONField(default=list)
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    expires_at = models.DateTimeField()
    state = models.CharField(
        max_length=12,
        default="ISSUED",
        choices=[(v, v) for v in ["ISSUED", "CONSUMED", "EXPIRED", "REVOKED"]],
    )
    consumed_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    correlation_id = models.UUIDField(default=uuid.uuid4)


class AccountToken(Record):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(
        max_length=16,
        choices=[("password_reset", "Recuperar contraseña"), ("email_change", "Cambiar correo")],
    )
    token_digest = models.CharField(max_length=64, unique=True)
    new_email = models.EmailField(blank=True)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)


class MfaCredential(Record):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="mfa_credential"
    )
    encrypted_secret = models.TextField()
    enabled_at = models.DateTimeField(null=True, blank=True)
    last_counter = models.BigIntegerField(default=-1)
    recovery_required = models.BooleanField(default=False)


class RecoveryCode(Record):
    credential = models.ForeignKey(
        MfaCredential, on_delete=models.PROTECT, related_name="recovery_codes"
    )
    digest = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    consumed_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)


class PortalSession(Record):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="portal_sessions"
    )
    institution = models.ForeignKey("real_estate.Institution", null=True, on_delete=models.PROTECT)
    key_digest = models.CharField(max_length=64, unique=True)
    authenticated_at = models.DateTimeField(default=timezone.now)
    last_activity_at = models.DateTimeField(default=timezone.now)
    absolute_expires_at = models.DateTimeField()
    mfa_at = models.DateTimeField(null=True, blank=True)
    reauthenticated_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    auth_version = models.PositiveBigIntegerField(default=0)
    recovery_only = models.BooleanField(default=False)
    administrative = models.BooleanField(default=False)


class AdministratorAppointment(Period):
    membership = models.ForeignKey(
        InstitutionMembership, on_delete=models.PROTECT, related_name="appointments"
    )
    authorized_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    reason = models.CharField(max_length=240)

    class Meta(Period.Meta):
        constraints = [interval_constraint("identity_appointment_interval")]


class AdministratorDutyPeriod(Period):
    appointment = models.ForeignKey(
        AdministratorAppointment, on_delete=models.PROTECT, related_name="duty_periods"
    )
    authorized_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    reason = models.CharField(max_length=240)
    substitute_for = models.ForeignKey(
        AdministratorAppointment,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="substitutions",
    )

    class Meta(Period.Meta):
        constraints = [interval_constraint("identity_duty_interval")]


class InstitutionPolicy(Record):
    institution = models.OneToOneField("real_estate.Institution", on_delete=models.PROTECT)
    administrator_protection = models.BooleanField(default=False)


class AttemptBucket(models.Model):
    key = models.CharField(primary_key=True, max_length=64)
    starts_at = models.DateTimeField(default=timezone.now)
    count = models.PositiveIntegerField(default=0)


class MailDelivery(Record):
    kind = models.CharField(max_length=32)
    recipient_digest = models.CharField(max_length=64)
    state = models.CharField(
        max_length=16,
        default="GENERATED",
        choices=[(v, v) for v in ["GENERATED", "CAPTURED", "FAILED"]],
    )
    delivered_at = models.DateTimeField(null=True, blank=True)
    # No token or message body in the database; capture happens only after commit.


class ImportReview(Record):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    institution = models.ForeignKey("real_estate.Institution", on_delete=models.PROTECT)
    building = models.ForeignKey("real_estate.Building", on_delete=models.PROTECT)
    file_hash = models.CharField(max_length=64)
    plan = models.JSONField()
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    purged_at = models.DateTimeField(null=True, blank=True)


class EmergencyRecovery(Record):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    institution = models.ForeignKey("real_estate.Institution", on_delete=models.PROTECT)
    reason = models.CharField(max_length=240)
    correlation_id = models.UUIDField(default=uuid.uuid4, unique=True)
