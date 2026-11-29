"""Resolve secret references from an endpoint profile (decision log row 5).

The profile holds only a pointer (`credman:…`, `env:…`, or `dpapi:…`). The secret itself never
lives in a file. Enterprise profiles cannot use `env:` (the schema already rejects it; this module
refuses it again so a hand-built dict can't sneak one through).
"""

from __future__ import annotations

import ctypes
import os
import sys
from dataclasses import dataclass
from typing import Any, Callable, Mapping


class SecretError(ValueError):
    """The secret can't be resolved. Message is safe to show; it never contains the secret."""


def _read_credman_windows(target: str) -> str:
    """Read a generic credential from Windows Credential Manager by target name."""
    if sys.platform != "win32":
        raise SecretError("Windows Credential Manager is only available on Windows")

    # advapi32 CredReadW. Structures match the Win32 layout for CRED_TYPE_GENERIC.
    class Credential(ctypes.Structure):
        _fields_ = [
            ("Flags", ctypes.c_uint32),
            ("Type", ctypes.c_uint32),
            ("TargetName", ctypes.c_wchar_p),
            ("Comment", ctypes.c_wchar_p),
            ("LastWritten", ctypes.c_uint64),
            ("CredentialBlobSize", ctypes.c_uint32),
            ("CredentialBlob", ctypes.POINTER(ctypes.c_char)),
            ("Persist", ctypes.c_uint32),
            ("AttributeCount", ctypes.c_uint32),
            ("Attributes", ctypes.c_void_p),
            ("TargetAlias", ctypes.c_wchar_p),
            ("UserName", ctypes.c_wchar_p),
        ]

    advapi32 = ctypes.windll.advapi32  # type: ignore[attr-defined]
    cred_ptr = ctypes.POINTER(Credential)()
    CRED_TYPE_GENERIC = 1
    if not advapi32.CredReadW(target, CRED_TYPE_GENERIC, 0, ctypes.byref(cred_ptr)):
        raise SecretError("no key is stored for this endpoint in Windows Credential Manager")
    try:
        cred = cred_ptr.contents
        raw = ctypes.string_at(cred.CredentialBlob, cred.CredentialBlobSize)
        # Credential Manager often stores a UTF-16 password blob; accept UTF-8 too.
        for encoding in ("utf-16-le", "utf-8"):
            try:
                value = raw.decode(encoding).rstrip("\x00")
            except UnicodeDecodeError:
                continue
            if value:
                return value
        raise SecretError("the stored credential is empty")
    finally:
        advapi32.CredFree(cred_ptr)


@dataclass(frozen=True)
class SecretStores:
    """Where each kind of secret reference is read from. Tests inject fakes; the app uses defaults."""

    env: Mapping[str, str] | None = None
    credman: Callable[[str], str] | None = None
    dpapi: Callable[[str], str] | None = None

    def read_env(self, name: str) -> str:
        source = self.env if self.env is not None else os.environ
        value = source.get(name)
        if not value:
            raise SecretError(f"environment variable {name} is not set")
        return value

    def read_credman(self, target: str) -> str:
        reader = self.credman if self.credman is not None else _read_credman_windows
        return reader(target)

    def read_dpapi(self, path: str) -> str:
        if self.dpapi is None:
            raise SecretError("DPAPI-encrypted secrets are not supported yet")
        return self.dpapi(path)


def resolve_secret(ref: str, *, profile_kind: str = "personal", stores: SecretStores | None = None) -> str:
    """Resolve one `secret_ref` to the secret string. Never logs or returns a partial secret on error."""
    stores = stores or SecretStores()
    if not isinstance(ref, str) or ":" not in ref:
        raise SecretError("secret reference is missing or malformed")
    kind, _, rest = ref.partition(":")
    if not rest or any(ch.isspace() for ch in rest):
        raise SecretError("secret reference is missing or malformed")
    if kind == "env":
        if profile_kind == "enterprise":
            raise SecretError("enterprise endpoints can't read secrets from environment variables")
        return stores.read_env(rest)
    if kind == "credman":
        return stores.read_credman(rest)
    if kind == "dpapi":
        return stores.read_dpapi(rest)
    raise SecretError(f"unknown secret store {kind!r}")


def resolve_api_key(profile: dict[str, Any], *, stores: SecretStores | None = None) -> str | None:
    """The API key for hosts that use one, or None for keyless methods (Entra ID, AWS, Google ADC)."""
    auth = profile.get("auth") or {}
    method = auth.get("method")
    if method in {"entra_id", "aws", "google_adc"}:
        return None
    if method != "api_key":
        raise SecretError(f"unsupported auth method {method!r}")
    ref = auth.get("secret_ref")
    if not ref:
        raise SecretError("endpoint settings are incomplete: auth.secret_ref")
    return resolve_secret(ref, profile_kind=str(profile.get("profile", "personal")), stores=stores)
