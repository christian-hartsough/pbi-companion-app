"""Limit tests for host coverage: every Claude host in our endpoint spec, through Pydantic AI.

Pydantic AI's provider officially lists the Claude API, Bedrock, Vertex and Foundry clients. Claude
Platform on AWS and Claude on Google Cloud (Anthropic managed) are not on that list, so these tests
send a real request through each host's official client (pointed at the fake server, with sign-in
skipped or stubbed) to prove each one works end to end. Every profile is first validated against
our own endpoint contract.
"""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from harness.fake_anthropic import Turn, text
from harness.scenario import BASE_PROFILE, rig

pytestmark = pytest.mark.anyio

REPO_ROOT = Path(__file__).resolve().parents[3]
SCHEMA = json.loads((REPO_ROOT / "config/schema/endpoint.schema.json").read_text(encoding="utf-8"))


def host(provider: str, connection: dict[str, Any] | None, auth: dict[str, Any], model: str = "claude-opus-5-5") -> dict[str, Any]:
    profile = deepcopy(BASE_PROFILE)
    profile.update(profile="enterprise", provider=provider, model=model, auth=auth, display_name=f"Contoso - {provider}")
    if connection is not None:
        profile["connection"] = connection
    return profile


ENTRA = {"method": "entra_id", "tenant_id": "00000000-0000-0000-0000-000000000000",
         "client_id": "11111111-1111-1111-1111-111111111111", "scope": "https://cognitiveservices.azure.com/.default"}

HOSTS: dict[str, dict[str, Any]] = {
    "claude_api": BASE_PROFILE,
    "foundry_entra_id": host("foundry", {"resource": "contoso-bi-ai", "deployment_hosting": "azure"}, ENTRA),
    "claude_platform_on_aws": host("anthropic_aws", {"aws_region": "us-east-1", "workspace_id": "wrkspc_contoso_bi"},
                                   {"method": "aws"}),
    "claude_on_google_cloud": host("anthropic_google_cloud", {"project_id": "contoso-bi-prod", "workspace_id": "wrkspc_contoso_bi"},
                                   {"method": "google_adc"}),
    "bedrock": host("bedrock", {"aws_region": "us-east-1"}, {"method": "aws"}, model="anthropic.claude-opus-5-5"),
    "vertex": host("vertex", {"project_id": "contoso-bi-prod", "region": "global"}, {"method": "google_adc"}),
    "gateway": host("gateway", {"base_url": "https://ai-gateway.contoso.example/anthropic", "protocol": "anthropic_messages"},
                    {"method": "api_key", "secret_ref": "credman:PBICompanion/gateway", "header": "x-api-key"}),
}


@pytest.mark.parametrize("name", list(HOSTS))
async def test_every_claude_host_works_through_pydantic_ai(tmp_path, name):
    profile = HOSTS[name]
    assert list(Draft202012Validator(SCHEMA).iter_errors(profile)) == [], "profile must satisfy our endpoint contract"

    async with rig(tmp_path, Turn(blocks=[text(f"Hello from {name}.")]), profile=profile) as r:
        out = await r.run("Hello")
        assert out.output == f"Hello from {name}."
        assert len(r.api.message_requests) == 1          # one request, one endpoint
        request = r.api.message_requests[0]
        # The configured model is what was asked for: in the body, or in the URL for Vertex.
        assert request.body.get("model") == profile["model"] or profile["model"] in request.path
        if name == "foundry_entra_id":
            assert request.headers.get("authorization") == "Bearer test-entra-token"  # keyless sign-in reached the wire
