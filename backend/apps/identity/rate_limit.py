"""Database-backed bounded attempt windows; no raw emails or addresses are retained."""

from datetime import timedelta

from django.conf import settings
from django.db import connection
from django.utils import timezone
from django.utils.crypto import salted_hmac


def rate_key(kind: str, value: str) -> str:
    return salted_hmac("identity-attempt:" + kind, value, algorithm="sha256").hexdigest()


def allow_attempt(kind: str, account: str, origin: str = "") -> bool:
    limit, seconds = settings.IDENTITY_RATE_LIMITS[kind]
    scopes = [
        ("account", account.strip().lower()[:254], limit, seconds),
        ("global", "all", 500, 60),
    ]
    if origin:
        scopes.append(("origin", origin[:64], 100, 900))
    allowed = True
    for scope, value, maximum, window in scopes:
        now = timezone.now()
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO identity_attemptbucket (key,starts_at,count) VALUES (%s,%s,1) "
                "ON CONFLICT (key) DO UPDATE SET "
                "count=CASE WHEN identity_attemptbucket.starts_at<=%s THEN 1 "
                "ELSE identity_attemptbucket.count+1 END, "
                "starts_at=CASE WHEN identity_attemptbucket.starts_at<=%s "
                "THEN EXCLUDED.starts_at ELSE identity_attemptbucket.starts_at END "
                "RETURNING count",
                [
                    rate_key(kind + ":" + scope, value),
                    now,
                    now - timedelta(seconds=window),
                    now - timedelta(seconds=window),
                ],
            )
            row = cursor.fetchone()
            assert row is not None
            allowed = row[0] <= maximum and allowed
    return allowed
