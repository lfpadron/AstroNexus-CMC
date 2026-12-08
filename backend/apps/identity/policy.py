"""Explicit grants. A role name alone never authorizes a request."""

from apps.documents.policy import DOCUMENT_PERMISSIONS, ROLE_DOCUMENT_GRANTS
from apps.documents.policy import READ_PERMISSIONS as DOCUMENT_READ_PERMISSIONS
from apps.documents.policy import ROLE_LABELS as DOCUMENT_ROLE_LABELS
from apps.tickets.policy import (
    OWN_PERMISSIONS,
    READ_PERMISSIONS,
    ROLE_TICKET_GRANTS,
    TICKET_PERMISSIONS,
)

SELF_PERMISSIONS = {
    "profile.view_self",
    "profile.update_self",
    "contact.manage_self",
    "office_relationship.view_self",
    "directory.manage_self_preferences",
}
REGISTRY_PERMISSIONS = {
    "registry.view_person",
    "registry.create_person",
    "registry.update_person",
    "registry.link_account",
    "legal_entity.view",
    "legal_entity.manage",
    "ownership.view",
    "ownership.manage",
    "representation.view",
    "representation.manage",
    "occupancy.view",
    "occupancy.manage",
    "office_relationship.view_authorized",
    "committee.view_appointments",
    "committee.manage_appointments",
    "registry.import",
    "registry.export",
}
IDENTITY_PERMISSIONS = {
    "identity.view_users",
    "identity.invite_users",
    "identity.resend_invitation",
    "identity.revoke_invitation",
    "identity.update_user",
    "identity.suspend_user",
    "identity.reactivate_user",
    "identity.deactivate_user",
    "identity.assign_role",
    "identity.revoke_role",
    "identity.revoke_sessions",
}
ORGANIZATION_PERMISSIONS = {
    "company.view",
    "company.manage",
    "service_area.view",
    "service_area.manage",
    "specialty.view",
    "specialty.manage",
}
REAL_ESTATE_PERMISSIONS = {
    "real_estate.view",
    "real_estate.create",
    "real_estate.update",
    "real_estate.change_status",
    "real_estate.rename_office",
    "real_estate.move_office",
    "real_estate.import",
    "real_estate.export",
}
AUDIT_PERMISSIONS = {"audit.view_administrative_events", "audit.export_administrative_events"}
ADMIN_PERMISSIONS = {"system_admin.manage_appointments", "system_admin.manage_duty_periods"}
ALL_PERMISSIONS = (
    SELF_PERMISSIONS
    | IDENTITY_PERMISSIONS
    | ORGANIZATION_PERMISSIONS
    | REAL_ESTATE_PERMISSIONS
    | AUDIT_PERMISSIONS
    | ADMIN_PERMISSIONS
    | REGISTRY_PERMISSIONS
)
ROLE_GRANTS = {
    "DOCTOR": SELF_PERMISSIONS,
    "OWNER": SELF_PERMISSIONS,
    "SERVICE_STAFF": SELF_PERMISSIONS | {"company.view", "service_area.view"},
    "AREA_MANAGER": SELF_PERMISSIONS | {"company.view", "service_area.view", "service_area.manage"},
    "PUBLISHER": SELF_PERMISSIONS,
    "COMMITTEE_MEMBER": SELF_PERMISSIONS | {"real_estate.view", "committee.view_appointments"},
    "SYSTEM_ADMIN": ALL_PERMISSIONS,
}
ROLE_LABELS = {
    "DOCTOR": "Médico",
    "OWNER": "Propietario",
    "SERVICE_STAFF": "Personal de servicio",
    "AREA_MANAGER": "Responsable de área",
    "PUBLISHER": "Publicador",
    "COMMITTEE_MEMBER": "Integrante del comité",
    "SYSTEM_ADMIN": "Administrador de sistemas",
}
SENSITIVE_PERMISSIONS = (
    ALL_PERMISSIONS
    - SELF_PERMISSIONS
    - {
        "identity.view_users",
        "company.view",
        "service_area.view",
        "specialty.view",
        "real_estate.view",
        "registry.view_person",
        "legal_entity.view",
        "ownership.view",
        "representation.view",
        "occupancy.view",
        "office_relationship.view_authorized",
        "committee.view_appointments",
    }
)

# F2 adds explicit business capabilities after freezing the historical technical grants.
# SYSTEM_ADMIN and PUBLISHER receive no ticket grants from their role alone.
ROLE_GRANTS["SYSTEM_ADMIN"] = set(ROLE_GRANTS["SYSTEM_ADMIN"])
for _role, _grants in ROLE_TICKET_GRANTS.items():
    ROLE_GRANTS[_role] = set(ROLE_GRANTS.get(_role, SELF_PERMISSIONS)) | _grants
ROLE_LABELS.update(
    TICKET_COORDINATOR="Coordinación de tickets", TICKET_SUPERVISOR="Supervisión de tickets"
)
SELF_PERMISSIONS = SELF_PERMISSIONS | OWN_PERMISSIONS
ALL_PERMISSIONS = ALL_PERMISSIONS | TICKET_PERMISSIONS
SENSITIVE_PERMISSIONS = SENSITIVE_PERMISSIONS | (TICKET_PERMISSIONS - READ_PERMISSIONS)

# F3 grants are appended after freezing the technical administrator's capabilities.
for _role, _grants in ROLE_DOCUMENT_GRANTS.items():
    ROLE_GRANTS[_role] = set(ROLE_GRANTS.get(_role, SELF_PERMISSIONS - OWN_PERMISSIONS)) | _grants
ROLE_LABELS.update(DOCUMENT_ROLE_LABELS)
ALL_PERMISSIONS = ALL_PERMISSIONS | DOCUMENT_PERMISSIONS
SENSITIVE_PERMISSIONS = SENSITIVE_PERMISSIONS | (DOCUMENT_PERMISSIONS - DOCUMENT_READ_PERMISSIONS)
