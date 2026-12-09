import io

import pyotp
import qrcode
from django.conf import settings
from django.contrib.auth import logout
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_http_methods, require_POST

from apps.core.models import User

from . import accounts, forms, mfa, sessions
from .authorization import request_context, require_permission
from .models import MfaCredential
from .portal import operation, page


def origin(request: HttpRequest) -> str:
    return str(request.META.get("REMOTE_ADDR", ""))


@require_http_methods(["GET", "POST"])
def login_view(request: HttpRequest) -> HttpResponse:
    form = forms.LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        success, user = operation(
            form, lambda: accounts.password_login(**form.cleaned_data, origin=origin(request))
        )
        if success:
            sessions.begin_authentication(request, user)
            if sessions.requires_mfa_setup(user):
                return redirect("portal:mfa-setup")
            if MfaCredential.objects.filter(user=user, enabled_at__isnull=False).exists():
                return redirect("portal:mfa")
            success, _ = operation(
                form,
                lambda: sessions.establish_session(
                    request, user.id, mfa=False, expected_version=user.auth_version
                ),
            )
            if success:
                return redirect("portal:home")
    return page(
        request,
        "Acceso al portal privado",
        form=form,
        submit="Iniciar sesión",
        intro="Acceso exclusivo mediante invitación institucional. Use su correo principal.",
        links=[("portal:password-reset", "Recuperar contraseña")],
    )


@require_http_methods(["GET", "POST"])
def activation(request: HttpRequest) -> HttpResponse:
    form = forms.ActivationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = {
            key: value
            for key, value in form.cleaned_data.items()
            if key not in {"token", "confirm"}
        }
        success, user = operation(
            form,
            lambda: accounts.activate_account(
                form.cleaned_data["token"], **data, origin=origin(request)
            ),
        )
        if success:
            if sessions.requires_mfa_setup(user):
                sessions.begin_authentication(request, user)
                return redirect("portal:mfa-setup")
            return page(
                request,
                "Cuenta activada",
                notice=(
                    "Su cuenta fue activada. Inicie sesión con su correo principal y contraseña."
                ),
                links=[("portal:login", "Ir al acceso")],
            )
    return page(
        request,
        "Activar invitación",
        form=form,
        submit="Activar cuenta",
        intro=(
            "Complete sus datos personales. Si ya tiene cuenta, use su contraseña actual y MFA;"
            " se conservará su perfil. Abrir el enlace no consume la invitación."
        ),
    )


@require_http_methods(["GET", "POST"])
def password_reset(request: HttpRequest) -> HttpResponse:
    form = forms.RecoveryRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        accounts.request_password_reset(form.cleaned_data["email"], origin=origin(request))
        return page(
            request,
            "Solicitud recibida",
            notice=(
                "Si los datos corresponden a una cuenta habilitada, recibirá instrucciones en "
                "el correo principal. En este entorno se capturan únicamente mensajes "
                "sintéticos en el buzón local."
            ),
            links=[("portal:login", "Volver al acceso")],
        )
    return page(request, "Recuperar contraseña", form=form, submit="Solicitar instrucciones")


@require_http_methods(["GET", "POST"])
def consume_link(request: HttpRequest, kind: str) -> HttpResponse:
    form = (forms.ResetForm if kind == "password_reset" else forms.TokenForm)(request.POST or None)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form,
            lambda: accounts.consume_account_link(
                form.cleaned_data["token"],
                kind=kind,
                password=form.cleaned_data.get("password", ""),
                origin=origin(request),
            ),
        )
        if success:
            logout(request)
            return page(
                request,
                "Cambio confirmado",
                notice=(
                    "El cambio quedó aplicado y las sesiones anteriores se revocaron. Inicie "
                    "sesión nuevamente; el MFA configurado se conserva."
                ),
                links=[("portal:login", "Ir al acceso")],
            )
    return page(
        request,
        "Restablecer contraseña" if kind == "password_reset" else "Confirmar correo principal",
        form=form,
        submit="Confirmar cambio",
    )


@require_http_methods(["GET", "POST"])
def factor_challenge(request: HttpRequest) -> HttpResponse:
    try:
        user = sessions.pending_user(request)
    except ValidationError:
        return redirect("portal:login")
    form = forms.FactorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        recovery = form.cleaned_data["recovery"]
        version = user.auth_version
        success, verified_version = operation(
            form,
            lambda: mfa.verify_factor(
                user.id,
                form.cleaned_data["code"],
                recovery=recovery,
                origin=origin(request),
                expected_version=version,
            ),
        )
        if success:
            if recovery:
                user.auth_version = verified_version
                sessions.begin_authentication(request, user, recovery=True)
                return redirect("portal:mfa-setup")
            sessions.establish_session(request, user.id, mfa=True, expected_version=version)
            return redirect("portal:home")
    return page(
        request,
        "Verificación en dos pasos",
        form=form,
        submit="Verificar código",
        intro=(
            "Ingrese un código de su aplicación. Cada código TOTP y cada código de recuperación"
            " puede utilizarse una sola vez."
        ),
    )


def enrollment_user(request: HttpRequest) -> User:
    if request.user.is_authenticated:
        context = request_context(request)
        require_permission(context, "profile.update_self", recent=True)
        return User.objects.get(id=context.actor_id)
    user = sessions.pending_user(request)
    step = request.session.get("authentication_step", {})
    if MfaCredential.objects.filter(user=user, enabled_at__isnull=False).exists() and not step.get(
        "recovery"
    ):
        raise PermissionDenied("Verifique el factor actual antes de reemplazarlo.")
    return user


@require_http_methods(["GET", "POST"])
def mfa_setup(request: HttpRequest) -> HttpResponse:
    try:
        user = enrollment_user(request)
    except ValidationError:
        return redirect("portal:login")
    if "mfa_enrollment" not in request.session:
        request.session["mfa_enrollment"] = mfa.prepare_enrollment(user)
    envelope = request.session["mfa_enrollment"]
    form = forms.EnrollmentForm(request.POST or None)
    success, secret = operation(form, lambda: mfa.enrollment_secret(envelope, user))
    if not success:
        request.session.pop("mfa_enrollment", None)
        return page(
            request,
            "Configuración vencida",
            form=form,
            links=[("portal:mfa-setup", "Reiniciar configuración")],
        )
    if request.method == "POST" and form.is_valid():
        success, enrollment = operation(
            form,
            lambda: mfa.complete_enrollment(
                user.id, envelope, form.cleaned_data["code"], origin=origin(request)
            ),
        )
        if success:
            sessions.establish_session(
                request, user.id, mfa=True, expected_version=enrollment.auth_version
            )
            return page(
                request,
                "MFA configurado",
                template="identity/recovery_codes.html",
                codes=enrollment.codes,
            )
    return page(
        request,
        "Configurar autenticación en dos pasos",
        template="identity/mfa_setup.html",
        form=form,
        secret=secret,
        submit="Confirmar MFA",
        intro=(
            "Agregue el código QR o la clave textual a su aplicación de autenticación y "
            "confirme con un código generado. No comparta esta información."
        ),
    )


@require_http_methods(["GET"])
def mfa_qr(request: HttpRequest) -> HttpResponse:
    try:
        user = enrollment_user(request)
        secret = mfa.enrollment_secret(request.session.get("mfa_enrollment", ""), user)
    except ValidationError:
        return HttpResponse(
            "Reinicie la configuración de MFA.", status=400, content_type="text/plain"
        )
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name="AstroNexus CMC")
    stream = io.BytesIO()
    qrcode.make(uri).save(stream)
    return HttpResponse(stream.getvalue(), content_type="image/png")


@require_http_methods(["GET", "POST"])
def reauthentication(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    form = forms.ReauthenticationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form, lambda: sessions.reauthenticate(request, context, **form.cleaned_data)
        )
        if success:
            return page(
                request,
                "Identidad confirmada",
                notice="Puede realizar operaciones sensibles durante los próximos cinco minutos.",
                links=[("portal:home", "Volver al inicio")],
            )
    return page(
        request,
        "Confirmar identidad",
        form=form,
        submit="Confirmar identidad",
        intro=(
            "Las operaciones sensibles requieren una confirmación reciente de contraseña y MFA "
            "cuando esté configurado."
        ),
    )


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    sessions.end_session(request)
    if getattr(settings, "PREVIEW_VERSION", ""):
        return redirect("/")
    return redirect("portal:login")


@require_http_methods(["GET", "POST"])
def change_password_view(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "profile.update_self", recent=True)
    form = forms.ChangePasswordForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form,
            lambda: accounts.change_password(
                context, form.cleaned_data["old_password"], form.cleaned_data["new_password"]
            ),
        )
        if success:
            sessions.end_session(request)
            return redirect("portal:login")
    return page(request, "Cambiar contraseña", form=form, submit="Cambiar y cerrar sesiones")


@require_http_methods(["GET", "POST"])
def recovery_codes(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "profile.update_self", recent=True)
    form = forms.ConfirmForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        success, codes = operation(form, lambda: mfa.regenerate_codes(context))
        if success:
            sessions.end_session(request)
            return page(
                request,
                "Códigos reemplazados",
                template="identity/recovery_codes.html",
                codes=codes,
            )
    return page(
        request,
        "Reemplazar códigos de recuperación",
        form=form,
        submit="Reemplazar y cerrar sesiones",
        intro="Se invalidarán los códigos anteriores y todas las sesiones.",
    )


@require_http_methods(["GET", "POST"])
def disable_factor(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    form = forms.ConfirmForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: mfa.disable_mfa(context))
        if success:
            sessions.end_session(request)
            return redirect("portal:login")
    return page(
        request,
        "Desactivar MFA opcional",
        form=form,
        submit="Desactivar y cerrar sesiones",
        intro="Los administradores de sistemas deben conservar MFA.",
    )
