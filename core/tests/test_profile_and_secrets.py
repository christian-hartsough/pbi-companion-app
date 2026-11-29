"""T-28: loading an endpoint profile from a file, and resolving the key from a secret store.

The profile never holds the key (decision log row 5). Credential Manager is the Windows store;
tests inject a fake so the suite stays offline and runs on Linux.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from companion.profile import (
    DEV_PROFILE_ENV,
    ProfileError,
    load_profile,
    profile_allowed_by_policy,
    resolve_endpoint,
)
from companion.secrets import SecretError, SecretStores, resolve_api_key, resolve_secret
from rig.scenario import BASE_PROFILE

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = REPO_ROOT / "config/examples/endpoint.personal-anthropic.jsonc"


def test_load_profile_reads_the_personal_example_and_strips_comments():
    profile = load_profile(EXAMPLE)
    assert profile["provider"] == "anthropic"
    assert profile["auth"]["secret_ref"] == "credman:PBICompanion/endpoint"
    assert "$schema" not in profile
    assert "fallback" not in profile


def test_load_profile_rejects_a_fallback_field(tmp_path):
    path = tmp_path / "bad.endpoint.json"
    path.write_text(json.dumps({**BASE_PROFILE, "fallback": {"model": "other"}}), encoding="utf-8")
    with pytest.raises(ProfileError, match="incomplete|additional|fallback"):
        load_profile(path)


def test_resolve_endpoint_prefers_machine_policy_managed_endpoint(tmp_path):
    policy = {
        "schema_version": 1,
        "allow_user_endpoint": False,
        "max_egress_tier": 1,
        "managed_endpoint": {
            **BASE_PROFILE,
            "profile": "enterprise",
            "display_name": "Contoso managed",
            "auth": {"method": "api_key", "secret_ref": "credman:PBICompanion/managed"},
        },
    }
    policy_path = tmp_path / "endpoint-policy.json"
    user_path = tmp_path / "endpoint.json"
    policy_path.write_text(json.dumps(policy), encoding="utf-8")
    user_path.write_text(json.dumps({**BASE_PROFILE, "display_name": "should not win"}), encoding="utf-8")

    loaded = resolve_endpoint(policy_path=policy_path, user_path=user_path)
    assert loaded is not None
    assert loaded.source == "machine_policy"
    assert loaded.profile["display_name"] == "Contoso managed"


def test_resolve_endpoint_loads_the_user_profile_when_policy_allows(tmp_path):
    policy = {
        "schema_version": 1,
        "allow_user_endpoint": True,
        "max_egress_tier": 1,
        "user_endpoint_rules": {"allowed_providers": ["anthropic"], "allowed_profiles": ["personal"]},
    }
    policy_path = tmp_path / "endpoint-policy.json"
    user_path = tmp_path / "endpoint.json"
    policy_path.write_text(json.dumps(policy), encoding="utf-8")
    user_path.write_text(json.dumps({**BASE_PROFILE, "display_name": "My key"}), encoding="utf-8")

    loaded = resolve_endpoint(policy_path=policy_path, user_path=user_path)
    assert loaded is not None
    assert loaded.source == "user"
    assert loaded.profile["display_name"] == "My key"


def test_resolve_endpoint_refuses_a_user_profile_the_policy_blocks(tmp_path):
    policy = {
        "schema_version": 1,
        "allow_user_endpoint": True,
        "max_egress_tier": 1,
        "user_endpoint_rules": {"allowed_profiles": ["enterprise"]},
    }
    policy_path = tmp_path / "endpoint-policy.json"
    user_path = tmp_path / "endpoint.json"
    policy_path.write_text(json.dumps(policy), encoding="utf-8")
    user_path.write_text(json.dumps(BASE_PROFILE), encoding="utf-8")

    with pytest.raises(ProfileError, match="doesn't allow this kind"):
        resolve_endpoint(policy_path=policy_path, user_path=user_path)


def test_resolve_endpoint_uses_a_developer_override_when_nothing_else_is_set(tmp_path, monkeypatch):
    override = tmp_path / "dev.endpoint.json"
    override.write_text(json.dumps({**BASE_PROFILE, "display_name": "Dev"}), encoding="utf-8")
    monkeypatch.setenv(DEV_PROFILE_ENV, str(override))

    loaded = resolve_endpoint(policy_path=tmp_path / "missing-policy.json", user_path=tmp_path / "missing-user.json")
    assert loaded is not None
    assert loaded.source == "override"
    assert loaded.profile["display_name"] == "Dev"


def test_resolve_endpoint_returns_none_when_nothing_is_configured(tmp_path, monkeypatch):
    monkeypatch.delenv(DEV_PROFILE_ENV, raising=False)
    assert resolve_endpoint(policy_path=tmp_path / "no.json", user_path=tmp_path / "no.json") is None


def test_policy_blocks_a_disallowed_gateway_host():
    policy = {
        "schema_version": 1,
        "allow_user_endpoint": True,
        "max_egress_tier": 1,
        "user_endpoint_rules": {"allowed_base_url_hosts": ["ai-gateway.contoso.example"]},
    }
    profile = {
        **BASE_PROFILE,
        "profile": "enterprise",
        "provider": "gateway",
        "connection": {"base_url": "https://other.example/anthropic", "protocol": "anthropic_messages"},
        "auth": {"method": "api_key", "secret_ref": "credman:PBICompanion/gateway", "header": "x-api-key"},
    }
    assert profile_allowed_by_policy(profile, policy) is not None


def test_resolve_secret_reads_credman_from_the_injected_store():
    stores = SecretStores(credman=lambda target: {"PBICompanion/endpoint": "sk-test-not-real"}[target])
    assert resolve_secret("credman:PBICompanion/endpoint", stores=stores) == "sk-test-not-real"


def test_resolve_secret_reads_env_for_personal_profiles_only():
    stores = SecretStores(env={"ANTHROPIC_API_KEY": "sk-from-env"})
    assert resolve_secret("env:ANTHROPIC_API_KEY", profile_kind="personal", stores=stores) == "sk-from-env"
    with pytest.raises(SecretError, match="enterprise"):
        resolve_secret("env:ANTHROPIC_API_KEY", profile_kind="enterprise", stores=stores)


def test_resolve_api_key_uses_the_profile_secret_ref():
    stores = SecretStores(credman=lambda target: "sk-from-credman")
    profile = {**BASE_PROFILE, "auth": {"method": "api_key", "secret_ref": "credman:PBICompanion/endpoint"}}
    assert resolve_api_key(profile, stores=stores) == "sk-from-credman"


def test_resolve_api_key_returns_none_for_keyless_methods():
    profile = {
        **BASE_PROFILE,
        "profile": "enterprise",
        "provider": "foundry",
        "connection": {"resource": "contoso-bi-ai", "deployment_hosting": "azure"},
        "auth": {
            "method": "entra_id",
            "tenant_id": "00000000-0000-0000-0000-000000000000",
            "client_id": "11111111-1111-1111-1111-111111111111",
            "scope": "https://cognitiveservices.azure.com/.default",
        },
    }
    assert resolve_api_key(profile) is None


def test_missing_credman_entry_is_a_clear_error():
    def missing(_target: str) -> str:
        raise SecretError("no key is stored for this endpoint in Windows Credential Manager")

    with pytest.raises(SecretError, match="Credential Manager"):
        resolve_secret("credman:PBICompanion/endpoint", stores=SecretStores(credman=missing))
