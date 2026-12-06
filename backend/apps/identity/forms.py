"""Explicit portal inputs; every mutation still passes through the domain services."""

from uuid import UUID

from django import forms

from .passwords import InstitutionPasswordValidator
from .policy import ROLE_LABELS


def password_field(label: str, *, new: bool = False, required: bool = True) -> forms.CharField:
    return forms.CharField(
        label=label,
        strip=False,
        required=required,
        max_length=20 if new else 256,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password" if new else "current-password"}
        ),
        help_text=InstitutionPasswordValidator().get_help_text() if new else "",
    )


class ConfirmForm(forms.Form):
    confirm = forms.BooleanField(label="Confirmo la operación indicada.")


class LoginForm(forms.Form):
    email = forms.EmailField(
        label="Correo principal", widget=forms.EmailInput(attrs={"autocomplete": "username"})
    )
    password = password_field("Contraseña")


class ActivationForm(ConfirmForm):
    token = forms.CharField(
        label="Código del enlace",
        widget=forms.PasswordInput(attrs={"autocomplete": "off", "data-link-token": "true"}),
        max_length=128,
    )
    first_name = forms.CharField(
        label="Nombre",
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={"autocomplete": "given-name"}),
    )
    last_name = forms.CharField(
        label="Apellidos",
        required=False,
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "family-name"}),
    )
    primary_phone = forms.CharField(
        label="Teléfono principal",
        required=False,
        max_length=32,
        widget=forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel"}),
    )
    password = password_field("Contraseña nueva (o actual si ya tiene cuenta)")
    factor = forms.CharField(
        label="Código MFA si ya tiene cuenta con MFA",
        required=False,
        max_length=64,
        widget=forms.PasswordInput(attrs={"autocomplete": "one-time-code"}),
    )


class RecoveryRequestForm(forms.Form):
    email = forms.EmailField(
        label="Correo principal", widget=forms.EmailInput(attrs={"autocomplete": "email"})
    )


class TokenForm(ConfirmForm):
    token = forms.CharField(
        label="Código del enlace",
        max_length=128,
        widget=forms.PasswordInput(attrs={"autocomplete": "off", "data-link-token": "true"}),
    )


class ResetForm(TokenForm):
    password = password_field("Contraseña nueva", new=True)


class ReauthenticationForm(forms.Form):
    password = password_field("Contraseña actual")
    factor = forms.CharField(
        label="Código MFA (si está configurado)",
        max_length=64,
        required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "one-time-code", "inputmode": "numeric"}),
    )


class ChangePasswordForm(ConfirmForm):
    old_password = password_field("Contraseña actual")
    new_password = password_field("Contraseña nueva", new=True)


class FactorForm(forms.Form):
    code = forms.CharField(
        label="Código de autenticación",
        max_length=64,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "one-time-code", "data-link-recovery": "true"}
        ),
    )
    recovery = forms.BooleanField(
        label="Estoy utilizando un código de recuperación", required=False
    )


class EnrollmentForm(ConfirmForm):
    code = forms.CharField(
        label="Código de seis dígitos de la aplicación",
        min_length=6,
        max_length=6,
        widget=forms.PasswordInput(attrs={"autocomplete": "one-time-code", "inputmode": "numeric"}),
    )


class ProfileForm(ConfirmForm):
    first_name = forms.CharField(label="Nombre", max_length=100)
    last_name = forms.CharField(label="Apellidos", max_length=150)
    primary_phone = forms.CharField(
        label="Teléfono principal",
        max_length=32,
        widget=forms.TextInput(attrs={"autocomplete": "tel"}),
    )


class EmailChangeForm(ConfirmForm):
    email = forms.EmailField(label="Nuevo correo principal")


class ContactForm(ConfirmForm):
    kind = forms.ChoiceField(label="Tipo", choices=[("email", "Correo"), ("phone", "Teléfono")])
    value = forms.CharField(label="Dato de contacto", max_length=254)
    label = forms.CharField(label="Etiqueta", max_length=80, required=False)
    active = forms.BooleanField(label="Contacto activo", required=False, initial=True)
    notification_authorized = forms.BooleanField(
        label="Autorizar notificaciones (requiere verificación)", required=False
    )


class InvitationForm(ConfirmForm):
    email = forms.EmailField(label="Correo principal de la persona")
    roles = forms.MultipleChoiceField(
        label="Roles iniciales",
        choices=list(ROLE_LABELS.items()),
        widget=forms.CheckboxSelectMultiple,
    )


class CatalogForm(ConfirmForm):
    code = forms.CharField(label="Código", max_length=32)
    name = forms.CharField(label="Nombre", max_length=120)
    description = forms.CharField(
        label="Descripción",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    active = forms.BooleanField(label="Activo", required=False, initial=True)


class ProfessionalForm(ConfirmForm):
    primary_specialty_id = forms.ChoiceField(label="Especialidad principal", required=False)
    additional_ids = forms.MultipleChoiceField(
        label="Especialidades adicionales", required=False, widget=forms.CheckboxSelectMultiple
    )


def date_field(label: str, *, required: bool = False) -> forms.DateTimeField:
    return forms.DateTimeField(
        label=label,
        required=required,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
    )


class RoleForm(ConfirmForm):
    membership_id = forms.ChoiceField(label="Persona y relación institucional")
    role_code = forms.ChoiceField(label="Rol", choices=list(ROLE_LABELS.items()))
    scope_type = forms.ChoiceField(
        label="Ámbito",
        choices=[
            ("institution", "Institución"),
            ("building", "Edificio"),
            ("service_area", "Área"),
        ],
    )
    scope_id = forms.TypedChoiceField(
        label="Edificio o área",
        required=False,
        coerce=UUID,
        empty_value=None,
        help_text=(
            "Seleccione un registro del tipo de ámbito indicado; "
            "para institución, use toda la institución."
        ),
    )
    starts_at = date_field("Inicio (vacío: ahora)")
    ends_at = date_field("Término (vacío: abierto)")


class AppointmentForm(ConfirmForm):
    membership_id = forms.ChoiceField(label="Persona")
    starts_at = date_field("Inicio (vacío: ahora)")
    ends_at = date_field("Término (vacío: abierto)")
    reason = forms.CharField(label="Motivo", min_length=8, max_length=240)


class DutyForm(ConfirmForm):
    appointment_id = forms.ChoiceField(label="Nombramiento")
    starts_at = date_field("Inicio (vacío: ahora)")
    ends_at = date_field("Término (vacío: abierto)")
    reason = forms.CharField(label="Motivo", min_length=8, max_length=240)


class VacationForm(ConfirmForm):
    duty_id = forms.ChoiceField(label="Periodo que se interrumpirá")
    substitute_id = forms.ChoiceField(label="Nombramiento de la persona suplente")
    starts_at = date_field("Inicio de vacaciones", required=True)
    ends_at = date_field("Regreso", required=True)
    reason = forms.CharField(label="Motivo", min_length=8, max_length=240)


class StaffForm(ConfirmForm):
    membership_id = forms.ChoiceField(label="Persona")
    company_id = forms.ChoiceField(label="Empresa")
    area_id = forms.ChoiceField(label="Área")
    is_manager = forms.BooleanField(label="Responsable del área", required=False)
    starts_at = date_field("Inicio (vacío: ahora)")
    ends_at = date_field("Término (vacío: abierto)")
