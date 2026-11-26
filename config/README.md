# Configuration contracts

The machine-checkable side of "plug in an endpoint". There is no application code yet; these files are the agreement the code will implement. The full design is in the [endpoint spec](../docs/architecture/llm-endpoint.md), and the rule behind it is [ADR-0001](../docs/adr/0001-single-llm-endpoint-no-fallback.md).

| File | Purpose |
|---|---|
| [`schema/endpoint.schema.json`](schema/endpoint.schema.json) | One LLM endpoint profile. There is no fallback field to fill in. |
| [`schema/endpoint-policy.schema.json`](schema/endpoint-policy.schema.json) | Machine policy that pins or constrains the endpoint. |
| [`examples/endpoint.personal-anthropic.jsonc`](examples/endpoint.personal-anthropic.jsonc) | Personal: your own Claude API key. |
| [`examples/endpoint.enterprise-foundry.jsonc`](examples/endpoint.enterprise-foundry.jsonc) | Enterprise: Claude in Microsoft Foundry with Entra ID sign-in. |
| [`examples/endpoint.enterprise-gateway.jsonc`](examples/endpoint.enterprise-gateway.jsonc) | Enterprise: the organization's LLM gateway. |
| [`examples/endpoint.enterprise-bedrock.jsonc`](examples/endpoint.enterprise-bedrock.jsonc) | Enterprise: Amazon Bedrock with AWS IAM Identity Center. |
| [`examples/endpoint-policy.locked.jsonc`](examples/endpoint-policy.locked.jsonc) | IT pins one endpoint; users cannot change it. |
| [`examples/endpoint-policy.allowlist.jsonc`](examples/endpoint-policy.allowlist.jsonc) | Users may plug in endpoints that match IT's rules. |

## Where these files live on a user's machine (planned)

| File | Location | Written by |
|---|---|---|
| Endpoint policy | `%ProgramData%\PBICompanion\policy\endpoint-policy.json` | Administrators, e.g. through Intune |
| User endpoint profile | `%LOCALAPPDATA%\PBICompanion\endpoint.json` | The Settings form, or an imported `*.endpoint.json` file |
| Secrets | Windows Credential Manager or a DPAPI-encrypted file | The Settings form, never these files |

## Rules the schemas enforce

- Exactly one endpoint. Unknown fields such as `fallback`, `secondary` or `endpoints` are rejected.
- `model_substitution` accepts only `"never"`, and there is nowhere to switch on provider-side model fallbacks.
- Each host accepts only its own connection fields and auth methods.
- Secrets appear only as references (`credman:`, `dpapi:`, or `env:` for personal and developer use). Enterprise profiles cannot use `env:`.
- Gateway `extra_headers` cannot carry credentials, and proxy URLs cannot embed them.
- `inference_geo` is rejected for Bedrock, Vertex and Foundry, where residency comes from the region or deployment.
- A policy with `managed_endpoint` cannot also allow user endpoints.

## Validating

```text
pip install "jsonschema>=4.18"
python tools/validate_config.py
```

The script checks every example, exercises every host, and confirms that a list of bad configurations is rejected, including every way we could think of to add a fallback. Editors that understand `$schema` (VS Code does) also validate the examples as you type.
