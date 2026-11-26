#!/usr/bin/env python3
"""Validate the endpoint configuration contracts in config/.

Three groups of checks:

1. Every file in config/examples/ is valid against its schema.
2. Hand-built profiles cover the hosts that have no example file, so every
   provider in the schema is exercised at least once.
3. Deliberately bad configurations are *rejected*. The most important ones try
   to sneak in a fallback or a second endpoint (ADR-0001).

Usage:
    pip install "jsonschema>=4.18"
    python tools/validate_config.py

Exits 0 when every check behaves as expected, 1 otherwise.
"""

from __future__ import annotations

import copy
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema.exceptions import best_match
from referencing import Registry, Resource

# --- Repository layout -------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = REPO_ROOT / "config" / "schema"
EXAMPLES_DIR = REPO_ROOT / "config" / "examples"

ENDPOINT_SCHEMA = "endpoint.schema.json"
POLICY_SCHEMA = "endpoint-policy.schema.json"

# Sentinel for variant(): remove a key instead of setting it.
DELETE = object()


# --- Loading -----------------------------------------------------------------


def strip_jsonc(text: str) -> str:
    """Remove // and /* */ comments from JSONC, leaving string contents untouched.

    A small state machine is enough: the only thing that matters is whether we
    are inside a string literal, where '//' is just part of a URL.
    """
    out: list[str] = []
    i, n = 0, len(text)
    in_string = False
    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                # Copy the escaped character as-is, so \" does not end the string.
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
            # Line comment: skip to the end of the line but keep the newline,
            # so JSON error messages still point at the right line.
            end = text.find("\n", i)
            i = n if end == -1 else end
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end == -1:
                raise ValueError("unterminated /* comment")
            i = end + 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def load_jsonc(path: Path) -> object:
    """Parse a .json or .jsonc file."""
    return json.loads(strip_jsonc(path.read_text(encoding="utf-8")))


def build_validators() -> dict[str, Draft202012Validator]:
    """Create one validator per schema.

    Both schemas go into a shared registry under their file names, which lets
    the policy schema's relative "$ref": "endpoint.schema.json" resolve the
    same way an editor resolves it next to the file on disk.
    """
    schemas = {name: load_jsonc(SCHEMA_DIR / name) for name in (ENDPOINT_SCHEMA, POLICY_SCHEMA)}
    registry = Registry().with_resources(
        (name, Resource.from_contents(schema)) for name, schema in schemas.items()
    )
    validators = {}
    for name, schema in schemas.items():
        Draft202012Validator.check_schema(schema)  # fail fast on a malformed schema
        validators[name] = Draft202012Validator(schema, registry=registry)
    return validators


# --- Building test documents --------------------------------------------------


def variant(base: dict, *changes: tuple[tuple[str, ...], object]) -> dict:
    """Deep-copy `base` and apply (path, value) changes. A value of DELETE removes the key."""
    doc = copy.deepcopy(base)
    for path, value in changes:
        target = doc
        for key in path[:-1]:
            target = target.setdefault(key, {})
        if value is DELETE:
            target.pop(path[-1], None)
        else:
            target[path[-1]] = value
    return doc


@dataclass
class Check:
    title: str
    schema: str
    document: object
    expect_valid: bool


def example_checks() -> tuple[list[Check], dict[str, dict]]:
    """Group 1: every example file must validate. Also returns the parsed
    examples so the other groups can build variants from them."""
    checks, parsed = [], {}
    for path in sorted(EXAMPLES_DIR.glob("*.json*")):
        doc = load_jsonc(path)
        parsed[path.name] = doc
        # Policy files are named endpoint-policy.*; everything else is an endpoint profile.
        schema = POLICY_SCHEMA if path.name.startswith("endpoint-policy.") else ENDPOINT_SCHEMA
        checks.append(Check(path.name, schema, doc, expect_valid=True))
    return checks, parsed


def extra_host_checks(ex: dict[str, dict]) -> list[Check]:
    """Group 2: hosts without an example file, plus valid edge cases."""
    personal = ex["endpoint.personal-anthropic.jsonc"]
    gateway = ex["endpoint.enterprise-gateway.jsonc"]
    # Start from the Bedrock example: it is the smallest enterprise profile.
    enterprise = ex["endpoint.enterprise-bedrock.jsonc"]

    def host(provider: str, model: str, connection: dict, auth: dict, **data_handling) -> dict:
        doc = variant(
            enterprise,
            (("provider",), provider),
            (("model",), model),
            (("connection",), connection),
            (("auth",), auth),
        )
        doc["data_handling"].update(data_handling)
        return doc

    return [
        Check(
            "Claude Platform on AWS (SigV4 via AWS profile)",
            ENDPOINT_SCHEMA,
            host(
                "anthropic_aws",
                "claude-opus-5-5",
                {"aws_region": "us-east-1", "workspace_id": "wrkspc_contoso_bi"},
                {"method": "aws", "profile": "contoso-bi"},
                inference_geo="us",
            ),
            True,
        ),
        Check(
            "Claude on Google Cloud, Anthropic managed (ADC)",
            ENDPOINT_SCHEMA,
            host(
                "anthropic_google_cloud",
                "claude-opus-5-5",
                {"project_id": "contoso-bi-prod", "workspace_id": "wrkspc_contoso_bi"},
                {"method": "google_adc"},
                inference_geo="us",
            ),
            True,
        ),
        Check(
            "Vertex AI (ADC, global region)",
            ENDPOINT_SCHEMA,
            host(
                "vertex",
                "claude-opus-5-5",
                {"project_id": "contoso-bi-prod", "region": "global"},
                {"method": "google_adc"},
            ),
            True,
        ),
        Check(
            "Gateway with an API key in a custom header",
            ENDPOINT_SCHEMA,
            variant(
                gateway,
                (
                    ("auth",),
                    {
                        "method": "api_key",
                        "secret_ref": "credman:PBICompanion/gateway",
                        "header": "ocp-apim-subscription-key",
                    },
                ),
            ),
            True,
        ),
        Check(
            "Personal profile reading its key from an env var (developer use)",
            ENDPOINT_SCHEMA,
            variant(personal, (("auth", "secret_ref"), "env:ANTHROPIC_API_KEY")),
            True,
        ),
    ]


def must_reject_checks(ex: dict[str, dict]) -> list[Check]:
    """Group 3: configurations the contract must refuse."""
    personal = ex["endpoint.personal-anthropic.jsonc"]
    foundry = ex["endpoint.enterprise-foundry.jsonc"]
    gateway = ex["endpoint.enterprise-gateway.jsonc"]
    bedrock = ex["endpoint.enterprise-bedrock.jsonc"]
    locked = ex["endpoint-policy.locked.jsonc"]
    allowlist = ex["endpoint-policy.allowlist.jsonc"]

    second_endpoint = {"provider": "anthropic", "model": "claude-sonnet-5-5"}

    def reject(title: str, schema: str, document: object) -> Check:
        return Check(title, schema, document, expect_valid=False)

    E, P = ENDPOINT_SCHEMA, POLICY_SCHEMA
    return [
        # ADR-0001: no second endpoint and no model substitution, in any spelling.
        reject("fallback block", E, variant(personal, (("fallback",), second_endpoint))),
        reject("list of endpoints", E, variant(personal, (("endpoints",), [second_endpoint]))),
        reject("secondary endpoint", E, variant(personal, (("secondary",), second_endpoint))),
        reject("model substitution allowed", E, variant(personal, (("model_substitution",), "allow"))),
        reject("server-side fallbacks in request settings", E, variant(personal, (("request", "fallbacks"), "default"))),
        reject("managed endpoint containing a fallback", P, variant(locked, (("managed_endpoint", "fallback"), second_endpoint))),
        # Secrets stay out of the file.
        reject("plaintext API key in the file", E, variant(personal, (("auth", "api_key"), "sk-ant-not-a-real-key"))),
        reject("enterprise profile reading its key from an env var", E,
               variant(personal, (("profile",), "enterprise"), (("auth", "secret_ref"), "env:ANTHROPIC_API_KEY"))),
        reject("credential header smuggled into gateway extra_headers", E,
               variant(gateway, (("connection", "extra_headers", "authorization"), "Bearer not-a-real-token"))),
        reject("proxy URL with embedded credentials", E,
               variant(gateway, (("network", "proxy"), "http://user:secret@proxy.contoso.example:8080"))),
        # Host-specific rules.
        reject("Bedrock with an API key", E,
               variant(bedrock, (("auth",), {"method": "api_key", "secret_ref": "credman:PBICompanion/endpoint"}))),
        reject("inference_geo on Bedrock", E, variant(bedrock, (("data_handling", "inference_geo"), "us"))),
        reject("Foundry without a declared deployment type", E,
               variant(foundry, (("connection", "deployment_hosting"), DELETE))),
        reject("gateway over plain http", E,
               variant(gateway, (("connection", "base_url"), "http://ai-gateway.contoso.example/anthropic"))),
        reject("unknown provider", E, variant(personal, (("provider",), "openai"))),
        reject("missing model", E, variant(personal, (("model",), DELETE))),
        # Policy rules.
        reject("managed endpoint while user endpoints are allowed", P,
               variant(locked, (("allow_user_endpoint",), True))),
        reject("user rules while user endpoints are disabled", P,
               variant(allowlist, (("allow_user_endpoint",), False))),
        reject("wildcard host in the allowlist", P,
               variant(allowlist, (("user_endpoint_rules", "allowed_base_url_hosts"), ["*.contoso.example"]))),
    ]


# --- Running -------------------------------------------------------------------


def shorten(message: str, limit: int = 110) -> str:
    """Keep one-line output readable; some validator messages echo whole documents."""
    return message if len(message) <= limit else message[: limit - 3] + "..."


def run() -> int:
    validators = build_validators()
    examples, parsed = example_checks()
    groups = [
        ("Examples (must validate)", examples),
        ("Other hosts and edge cases (must validate)", extra_host_checks(parsed)),
        ("Bad configurations (must be rejected)", must_reject_checks(parsed)),
    ]

    failures = total = 0
    for heading, checks in groups:
        print(heading)
        for check in checks:
            total += 1
            error = best_match(validators[check.schema].iter_errors(check.document))
            ok = (error is None) == check.expect_valid
            failures += not ok
            if check.expect_valid:
                detail = "" if error is None else f"  <- {shorten(error.message)}"
            else:
                # Show why it was rejected: it documents the rule doing the work.
                detail = "  <- ACCEPTED, but must be rejected" if error is None else f"  ({shorten(error.message)})"
            print(f"  {'PASS' if ok else 'FAIL'}  {check.title}{detail}")
        print()

    print(f"{total - failures} of {total} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(run())
