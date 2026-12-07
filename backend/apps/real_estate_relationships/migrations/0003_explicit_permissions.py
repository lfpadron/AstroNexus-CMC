"""Only missing grants are added; previously revoked grants stay revoked."""

from django.db import migrations

SELF = {"office_relationship.view_self", "directory.manage_self_preferences"}
ADMIN = {
    "registry.view_person", "registry.create_person", "registry.update_person", "registry.link_account",
    "legal_entity.view", "legal_entity.manage", "ownership.view", "ownership.manage",
    "representation.view", "representation.manage", "occupancy.view", "occupancy.manage",
    "office_relationship.view_authorized", "committee.view_appointments", "committee.manage_appointments",
    "registry.import", "registry.export",
}


def grant_missing(apps, schema_editor):
    permission = apps.get_model("identity", "Permission")
    role = apps.get_model("identity", "Role")
    grant = apps.get_model("identity", "RolePermission")
    permissions = {code: permission.objects.get_or_create(code=code, defaults={"label": code})[0] for code in sorted(SELF | ADMIN)}
    for item in role.objects.filter(code__in=["DOCTOR", "OWNER", "SERVICE_STAFF", "AREA_MANAGER", "PUBLISHER", "COMMITTEE_MEMBER", "SYSTEM_ADMIN"]):
        allowed = SELF | (ADMIN if item.code == "SYSTEM_ADMIN" else {"committee.view_appointments"} if item.code == "COMMITTEE_MEMBER" else set())
        for code in sorted(allowed):
            grant.objects.get_or_create(role=item, permission=permissions[code])


class Migration(migrations.Migration):
    dependencies = [("real_estate_relationships", "0002_database_guards"), ("audit", "0010_registry_context")]
    operations = [migrations.RunPython(grant_missing, reverse_code=migrations.RunPython.noop)]
