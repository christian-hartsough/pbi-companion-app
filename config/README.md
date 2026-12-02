# Configuration contracts

The machine-checkable side of "plug in an endpoint". The core loads these files through [`companion/profile.py`](../core/companion/profile.py) and resolves secrets through [`companion/secrets.py`](../core/companion/secrets.py) (T-28). The full design is in the [endpoint spec](../docs/architecture/llm-endpoint.md), and the rule behind it is [ADR-0001](../docs/adr/0001-single-llm-endpoint-no-fallback.md).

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
| [`pricing/catalog.example.json`](pricing/catalog.example.json) | Example AI Efficiency price catalog (fixture rates for tests / demo). Not live invoice prices. |

## AI Efficiency pricing

Copy `pricing/catalog.example.json` to `%LOCALAPPDATA%\PBICompanion\pricing\catalog.json` (or your `--data-root`) and edit provider/model rates. Historical ledger rows keep the snapshot applied at request time; updating the catalog does not reprice old events. The example file's `fixture-model` rates match the Efficiency spec §6.2 acceptance fixture — do not seed real usage with those dollars outside tests or labeled demo mode.

## Where these files live on a user's machine

| File | Location | Written by |
|---|---|---|
| Endpoint policy | `%ProgramData%\PBICompanion\policy\endpoint-policy.json` | Administrators, e.g. through Intune |
| User endpoint profile | `%LOCALAPPDATA%\PBICompanion\endpoint.json` | The Settings form, or an imported `*.endpoint.json` file |
| Price catalog | `%LOCALAPPDATA%\PBICompanion\pricing\catalog.json` | Copied/edited from `config/pricing/catalog.example.json` |
| Usage ledger | `%LOCALAPPDATA%\PBICompanion\usage\<session_id>.jsonl` | Append-only by the Efficiency service (metadata only) |
| Secrets | Windows Credential Manager (`credman:`) or a DPAPI-encrypted file (`dpapi:`, not built yet) | The Settings form, never these files |

Developer builds may set `PBI_COMPANION_ENDPOINT` to a profile path when no machine policy exists ([spec §5](../docs/architecture/llm-endpoint.md#5-where-the-active-profile-comes-from)).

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
