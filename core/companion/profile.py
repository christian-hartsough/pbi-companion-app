"""Load and validate an endpoint profile from a file (endpoint spec §4 and §5).

The file never holds a secret (decision log row 5): only a reference such as `credman:…` or
`env:…`. Machine policy, when present, wins over the user profile. Developer builds may pass an
override path when no machine policy exists.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

# Schema files live with the repo's config contract. Tests and the packaged app both find them here.
_SCHEMA_DIR = Path(__file__).resolve().parents[2] / "config" / "schema"
_ENDPOINT_SCHEMA_NAME = "endpoint.schema.json"
_POLICY_SCHEMA_NAME = "endpoint-policy.schema.json"

# Well-known Windows locations (endpoint spec §5). Overridable in tests.
PROGRAMDATA_POLICY = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "PBICompanion" / "policy" / "endpoint-policy.json"
LOCALAPPDATA_PROFILE = Path(os.environ.get("LOCALAPPDATA", r"C:\Users\Public")) / "PBICompanion" / "endpoint.json"

# Developer builds may point at a profile when no machine policy exists (spec §5).
DEV_PROFILE_ENV = "PBI_COMPANION_ENDPOINT"


class ProfileError(ValueError):
    """The profile or policy file can't be used. Message is safe to show on the endpoint card."""


def strip_jsonc(text: str) -> str:
    """Remove // and /* */ comments from JSONC, leaving string contents untouched."""
    out: list[str] = []
    i, n = 0, len(text)
    in_string = False
    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_string = False
            i += 1
        elif ch == '"':
            in_string = True
            out.append(ch)
            i += 1
        elif text.startswith("//", i):
            end = text.find("\n", i)
            i = n if end == -1 else end
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end == -1:
                raise ProfileError("the file has an unclosed /* comment")
            i = end + 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _load_jsonc(path: Path) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise ProfileError(f"no file at {path}") from exc
    except OSError as exc:
        raise ProfileError(f"can't read {path}: {exc}") from exc
    try:
        return json.loads(strip_jsonc(text))
    except (json.JSONDecodeError, ValueError) as exc:
        raise ProfileError(f"{path.name} is not valid JSON: {exc}") from exc


def _registry() -> Registry:
    resources = []
    for name in (_ENDPOINT_SCHEMA_NAME, _POLICY_SCHEMA_NAME):
        raw = json.loads((_SCHEMA_DIR / name).read_text(encoding="utf-8"))
        resources.append((name, Resource.from_contents(raw)))
    return Registry().with_resources(resources)


def _validator(schema_name: str) -> Draft202012Validator:
    registry = _registry()
    schema = json.loads((_SCHEMA_DIR / schema_name).read_text(encoding="utf-8"))
    return Draft202012Validator(schema, registry=registry)


def validate_profile(profile: dict[str, Any]) -> None:
    """Raise ProfileError if the profile fails the endpoint schema."""
    errors = sorted(_validator(_ENDPOINT_SCHEMA_NAME).iter_errors(profile), key=lambda e: list(e.path))
    if errors:
        err = errors[0]
        path = ".".join(str(p) for p in err.path) or "(root)"
        raise ProfileError(f"endpoint settings are incomplete: {path}: {err.message}")


def validate_policy(policy: dict[str, Any]) -> None:
    """Raise ProfileError if the policy fails the policy schema."""
    errors = sorted(_validator(_POLICY_SCHEMA_NAME).iter_errors(policy), key=lambda e: list(e.path))
    if errors:
        err = errors[0]
        path = ".".join(str(p) for p in err.path) or "(root)"
        raise ProfileError(f"endpoint policy is invalid: {path}: {err.message}")


def load_profile(path: Path | str) -> dict[str, Any]:
    """Read one endpoint profile file, strip comments, and validate it."""
    data = _load_jsonc(Path(path))
    if not isinstance(data, dict):
        raise ProfileError("an endpoint profile must be a JSON object")
    data.pop("$schema", None)  # editor hint only
    validate_profile(data)
    return data


def load_policy(path: Path | str) -> dict[str, Any]:
    """Read one endpoint-policy file, strip comments, and validate it."""
    data = _load_jsonc(Path(path))
    if not isinstance(data, dict):
        raise ProfileError("an endpoint policy must be a JSON object")
    data.pop("$schema", None)
    validate_policy(data)
    return data


def _host_of_url(url: str) -> str:
    # https://host/... — credentials are already banned by the schema.
    without_scheme = url.split("://", 1)[-1]
    return without_scheme.split("/", 1)[0].split(":", 1)[0].lower()


def profile_allowed_by_policy(profile: dict[str, Any], policy: dict[str, Any]) -> str | None:
    """Return a refusal reason if the policy blocks this profile, else None."""
    if policy.get("managed_endpoint") is not None:
        return "your organization manages the endpoint on this device"
    if not policy.get("allow_user_endpoint", False):
        return "your organization doesn't allow plugging in an endpoint"
    rules = policy.get("user_endpoint_rules") or {}
    if allowed := rules.get("allowed_profiles"):
        if profile.get("profile") not in allowed:
            return "your organization doesn't allow this kind of endpoint"
    if allowed := rules.get("allowed_providers"):
        if profile.get("provider") not in allowed:
            return "your organization doesn't allow this endpoint host"
    if allowed := rules.get("allowed_auth_methods"):
        if profile.get("auth", {}).get("method") not in allowed:
            return "your organization doesn't allow this sign-in method"
    if allowed := rules.get("allowed_models"):
        if profile.get("model") not in allowed:
            return "your organization doesn't allow this model"
    if allowed := rules.get("allowed_base_url_hosts"):
        connection = profile.get("connection") or {}
        url = connection.get("base_url")
        if url and _host_of_url(url) not in {h.lower() for h in allowed}:
            return "your organization doesn't allow this endpoint address"
    return None


@dataclass(frozen=True)
class LoadedEndpoint:
    """The one active endpoint, after resolution (spec §5)."""

    profile: dict[str, Any]
    source: str  # "machine_policy" | "user" | "override"
    policy: dict[str, Any] | None = None
    path: Path | None = None


def resolve_endpoint(
    *,
    policy_path: Path | None = None,
    user_path: Path | None = None,
    override_path: Path | None = None,
) -> LoadedEndpoint | None:
    """Pick the active endpoint: machine policy, then user profile, then a developer override.

    Returns None when nothing is configured (AI features off). Raises ProfileError when a file
    exists but can't be used.
    """
    policy_file = policy_path if policy_path is not None else PROGRAMDATA_POLICY
    user_file = user_path if user_path is not None else LOCALAPPDATA_PROFILE
    if override_path is None:
        env_override = os.environ.get(DEV_PROFILE_ENV)
        override_path = Path(env_override) if env_override else None

    policy: dict[str, Any] | None = None
    if policy_file.is_file():
        policy = load_policy(policy_file)
        managed = policy.get("managed_endpoint")
        if managed is not None:
            managed = dict(managed)
            managed.pop("$schema", None)
            validate_profile(managed)
            return LoadedEndpoint(profile=managed, source="machine_policy", policy=policy, path=policy_file)

    if user_file.is_file():
        profile = load_profile(user_file)
        if policy is not None:
            if reason := profile_allowed_by_policy(profile, policy):
                raise ProfileError(reason)
        return LoadedEndpoint(profile=profile, source="user", policy=policy, path=user_file)

    if policy is None and override_path is not None:
        profile = load_profile(override_path)
        return LoadedEndpoint(profile=profile, source="override", policy=None, path=Path(override_path))

    return None
