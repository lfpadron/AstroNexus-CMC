from django.urls import path, register_converter

from . import admin_views, audit_views, auth_views, real_estate_views, views


class CatalogKind:
    regex = "institution|campus|building|floor|office"

    def to_python(self, value: str) -> str:
        return value

    def to_url(self, value: str) -> str:
        return value


class CreatableKind(CatalogKind):
    regex = "campus|building|floor|office"


register_converter(CatalogKind, "catalog_kind")
register_converter(CreatableKind, "creatable_kind")
app_name = "portal"
urlpatterns = [
    path("", views.home, name="home"),
    path("login/", auth_views.login_view, name="login"),
    path("logout/", auth_views.logout_view, name="logout"),
    path("activate/", auth_views.activation, name="activate"),
    path("password/reset/", auth_views.password_reset, name="password-reset"),
    path(
        "password/reset/confirm/",
        auth_views.consume_link,
        {"kind": "password_reset"},
        name="password-reset-confirm",
    ),
    path("password/change/", auth_views.change_password_view, name="password-change"),
    path("reauthenticate/", auth_views.reauthentication, name="reauthenticate"),
    path("mfa/", auth_views.factor_challenge, name="mfa"),
    path("mfa/setup/", auth_views.mfa_setup, name="mfa-setup"),
    path("mfa/qr/", auth_views.mfa_qr, name="mfa-qr"),
    path("mfa/recovery-codes/", auth_views.recovery_codes, name="recovery-codes"),
    path("mfa/disable/", auth_views.disable_factor, name="disable-mfa"),
    path("profile/", views.profile, name="profile"),
    path("profile/contacts/", views.contacts, name="contacts"),
    path("profile/contacts/<uuid:identifier>/", views.contacts, name="contact-edit"),
    path("profile/professional/", views.professional, name="professional"),
    path("profile/email/", views.email_change, name="email-change"),
    path(
        "profile/email/confirm/",
        auth_views.consume_link,
        {"kind": "email_change"},
        name="email-confirm",
    ),
    path("sessions/", views.session_list, name="sessions"),
    path("session-status/", views.session_status, name="session-status"),
    path("admin/", views.users, name="admin"),
    path("admin/users/", views.users, name="users"),
    path("admin/users/<uuid:user_id>/", views.user_detail, name="user-detail"),
    path("admin/users/<uuid:user_id>/edit/", views.user_edit, name="user-edit"),
    path("admin/invitations/", views.invitations, name="invitations"),
    path("admin/invitations/<uuid:identifier>/", views.invitation_manage, name="invitation-manage"),
    path("admin/roles/", views.roles, name="roles"),
    path("admin/roles/<uuid:identifier>/revoke/", views.role_revoke, name="role-revoke"),
    path("admin/roles/permissions/", views.permission_matrix, name="permission-matrix"),
    path("admin/administrators/", admin_views.administrator_list, name="administrators"),
    path("admin/administrators/duties/", admin_views.duties, name="duties"),
    path("admin/administrators/vacation/", admin_views.vacation, name="vacation"),
    path("admin/administrators/duties/<uuid:identifier>/", admin_views.duty_edit, name="duty-edit"),
    path(
        "admin/administrators/<uuid:identifier>/end/",
        admin_views.appointment_end,
        name="appointment-end",
    ),
    path("admin/staff/", admin_views.staff, name="staff"),
    path("admin/staff/<uuid:identifier>/end/", admin_views.staff_end, name="staff-end"),
    path("admin/audit/", audit_views.audit, name="audit"),
    path("admin/real-estate/", real_estate_views.catalog, name="real-estate"),
    path(
        "admin/real-estate/<catalog_kind:kind>/", real_estate_views.catalog, name="real-estate-kind"
    ),
    path(
        "admin/real-estate/<creatable_kind:kind>/new/",
        real_estate_views.create,
        name="real-estate-create",
    ),
    path(
        "admin/real-estate/<catalog_kind:kind>/<uuid:identifier>/edit/",
        real_estate_views.edit,
        name="real-estate-edit",
    ),
    path(
        "admin/real-estate/<catalog_kind:kind>/<uuid:identifier>/status/",
        real_estate_views.explicit_change,
        {"action": "status"},
        name="real-estate-status",
    ),
    path(
        "admin/real-estate/office/<uuid:identifier>/rename/",
        real_estate_views.explicit_change,
        {"kind": "office", "action": "rename"},
        name="office-rename",
    ),
    path(
        "admin/real-estate/office/<uuid:identifier>/move/",
        real_estate_views.explicit_change,
        {"kind": "office", "action": "move"},
        name="office-move",
    ),
    path(
        "admin/real-estate/building/<uuid:building_id>/import/",
        real_estate_views.upload,
        name="excel-upload",
    ),
    path(
        "admin/real-estate/building/<uuid:building_id>/export/",
        real_estate_views.export,
        name="excel-export",
    ),
    path(
        "admin/real-estate/review/<uuid:identifier>/", real_estate_views.review, name="excel-review"
    ),
]
for kind, route in [
    ("company", "companies"),
    ("service_area", "service-areas"),
    ("specialty", "specialties"),
]:
    urlpatterns.extend(
        [
            path(f"admin/{route}/", admin_views.catalog, {"kind": kind}, name=route),
            path(
                f"admin/{route}/<uuid:identifier>/",
                admin_views.catalog,
                {"kind": kind},
                name=route + "-edit",
            ),
        ]
    )
