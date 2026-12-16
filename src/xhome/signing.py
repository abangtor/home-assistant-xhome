"""Signing helpers copied from the Android app's request builders."""

from __future__ import annotations

import hashlib
import os

from .exceptions import XHomeAuthError


def signing_credentials(api_key: str | None = None, signing_salt: str | None = None) -> tuple[str, str]:
    """Resolve private signing configuration; never provide embedded defaults."""

    api_key = (api_key or os.environ.get("XHOME_API_KEY", "")).strip()
    signing_salt = (signing_salt or os.environ.get("XHOME_SIGNING_SALT", "")).strip()
    if not api_key or not signing_salt:
        raise XHomeAuthError(
            "Configure api_key and signing_salt privately, or set XHOME_API_KEY and XHOME_SIGNING_SALT"
        )
    return api_key, signing_salt


def sha1_hex(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()


def login_sign(
    username: str, password: str, timestamp: int, *, api_key: str | None = None, signing_salt: str | None = None
) -> str:
    api_key, signing_salt = signing_credentials(api_key, signing_salt)
    value = f"{username}{api_key}{password}{signing_salt}{timestamp}".lower()
    return sha1_hex(value)


def token_time_sign(
    token: str, subject: str | int, timestamp: int, *, api_key: str | None = None, signing_salt: str | None = None
) -> str:
    api_key, signing_salt = signing_credentials(api_key, signing_salt)
    return sha1_hex(f"{token}{api_key}{subject}{signing_salt}{timestamp}")


def token_subject_sign(
    token: str, subject: str | int, *, api_key: str | None = None, signing_salt: str | None = None
) -> str:
    api_key, signing_salt = signing_credentials(api_key, signing_salt)
    return sha1_hex(f"{token}{api_key}{subject}{signing_salt}")
