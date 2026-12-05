"""Permanent account identity; institutional authorization lives in apps.identity."""

import uuid
from typing import Any, ClassVar

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class UserManager(BaseUserManager["User"]):
    def create_user(self, email: str, password: str | None = None, **extra: Any) -> User:
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email.strip()).lower()
        validate_email(email)
        extra.setdefault("account_state", "ACTIVE" if extra.get("is_active", True) else "SUSPENDED")
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra: Any) -> User:
        raise ValidationError("Administrative accounts are outside F0.1 scope")


class User(AbstractBaseUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(_("correo electrónico"), unique=True)
    is_active = models.BooleanField(default=True)
    account_state = models.CharField(
        max_length=24,
        default="ACTIVE",
        choices=[
            (value, value) for value in ["PENDING_ACTIVATION", "ACTIVE", "SUSPENDED", "DEACTIVATED"]
        ],
    )
    auth_version = models.PositiveBigIntegerField(default=0)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    class Meta:
        constraints = [models.UniqueConstraint(Lower("email"), name="core_user_email_ci_unique")]

    def __str__(self) -> str:
        return str(self.pk)
