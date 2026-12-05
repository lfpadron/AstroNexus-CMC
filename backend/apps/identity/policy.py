"""Explicit grants. A role name alone never authorizes a request."""

SELF_PERMISSIONS = {"profile.view_self", "profile.update_self", "contact.manage_self"}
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
)
ROLE_GRANTS = {
    "DOCTOR": SELF_PERMISSIONS,
    "OWNER": SELF_PERMISSIONS,
    "SERVICE_STAFF": SELF_PERMISSIONS | {"company.view", "service_area.view"},
    "AREA_MANAGER": SELF_PERMISSIONS | {"company.view", "service_area.view", "service_area.manage"},
    "PUBLISHER": SELF_PERMISSIONS,
    "COMMITTEE_MEMBER": SELF_PERMISSIONS | {"real_estate.view"},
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
    }
)
