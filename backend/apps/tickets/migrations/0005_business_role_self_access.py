"""New business roles retain ordinary self-service without technical administration."""

from django.db import migrations


def self_access(apps, schema_editor):
    Role = apps.get_model("identity", "Role")
    Permission = apps.get_model("identity", "Permission")
    RolePermission = apps.get_model("identity", "RolePermission")
    for role in Role.objects.filter(code__in=["TICKET_COORDINATOR", "TICKET_SUPERVISOR"]):
        for code in ["profile.view_self", "profile.update_self", "contact.manage_self", "office_relationship.view_self", "directory.manage_self_preferences"]:
            permission, _ = Permission.objects.get_or_create(code=code, defaults={"label": code})
            RolePermission.objects.get_or_create(role=role, permission=permission)


class Migration(migrations.Migration):
    dependencies = [("tickets", "0004_additional_guards")]
    operations = [migrations.RunPython(self_access)]
