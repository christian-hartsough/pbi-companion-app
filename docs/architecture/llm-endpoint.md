# LLM endpoint: the plug-in contract

- **Status:** Draft v0.1
- **Implements:** [ADR-0001: exactly one LLM endpoint, no fallback](../adr/0001-single-llm-endpoint-no-fallback.md)
- **Schemas:** [`endpoint.schema.json`](../../config/schema/endpoint.schema.json) · [`endpoint-policy.schema.json`](../../config/schema/endpoint-policy.schema.json)
- **Examples:** [`config/examples/`](../../config/examples/)

## 1. What "plug in an endpoint" means

An **endpoint profile** is a small file, or the Settings form that writes it. It says three things: where Claude is hosted, which model, and how to authenticate. It never contains a secret, so an organization can publish one on the intranet or push it with Intune, and a person can import it with one click. Personal users fill in the same form with their own API key, and the key goes to the Windows credential store, not the file.

Exactly one profile is active at a time. There is no built-in default and no fallback.

## 2. Scope: Claude now, a ChatGPT version later

**Decided ([ADR-0004](../adr/0004-claude-first-chatgpt-later.md)).** v1 supports **Claude on any host**: one wire protocol (the Anthropic Messages API), many places to run it. A version for OpenAI's GPT models comes later as another endpoint type, through OpenAI or Azure OpenAI, with its own adapter and its own validation. It is an alternative an organization picks, never a fallback: one endpoint at a time ([ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md)). The schema grows then: new `provider` values and a schema version bump. `connection.protocol` on the `gateway` provider is where a GPT-speaking gateway would plug in.

## 3. Supported hosts

| `provider` | Host | Operated by | Auth methods | Required `connection` fields | Model ID form |
|---|---|---|---|---|---|
| `anthropic` | Claude API | Anthropic | `api_key` | none | `claude-opus-5-5` |
| `anthropic_aws` | Claude Platform on AWS | Anthropic, with AWS IAM and AWS billing | `aws` | `aws_region`, `workspace_id` | `claude-opus-5-5` |
| `anthropic_google_cloud` | Claude Models on Google Cloud (Anthropic managed) | Anthropic, with Google IAM and Google billing | `google_adc` | `project_id`, `workspace_id` | `claude-opus-5-5` |
| `bedrock` | Amazon Bedrock | AWS | `aws` | `aws_region` | `anthropic.claude-opus-5-5` |
| `vertex` | Vertex AI (Google managed) | Google | `google_adc` | `project_id`, `region` | `claude-opus-5-5` |
| `foundry` | Microsoft Foundry | Depends on deployment type (Hosted on Azure / Hosted on Anthropic) | `entra_id`, `api_key` | `resource` or `base_url`, plus `deployment_hosting` | Deployment name |
| `gateway` | The organization's LLM gateway, speaking the Anthropic Messages API | The organization | `entra_id`, `api_key` | `base_url`, `protocol` | Whatever the gateway routes on |

Notes:
- **One adapter family for Claude.** Each provider maps to the official Anthropic SDK client for that host. After construction every host exposes the same Messages interface, so the agent loop never branches on the host. `gateway` uses the first-party client pointed at the gateway URL. The client library choice is pending [D-05](../brainstorm/open-questions.md#d-05).
- **Hosts are not identical.** Some features exist only on some hosts (for example, the Models API and the `inference_geo` setting are available only on Anthropic-operated hosts). The preflight in section 7 discovers what matters instead of assuming it.
- **Model-specific request rules** (for example, current models that reject forced tool choice, or that cannot turn reasoning off) live inside the adapter, keyed by model family, so the profile stays simple.
- **The model IDs above are examples, not defaults.** Presets may suggest one; the profile always names the model explicitly.

## 4. The profile, field by field

| Field | Required | Purpose |
|---|---|---|
| `schema_version` | yes | `1`. |
| `display_name` | yes | Shown on the endpoint card and written to the audit log. |
| `profile` | yes | `personal` or `enterprise`. Enterprise profiles cannot read secrets from environment variables. |
| `provider` | yes | One of the hosts above. Selects which `connection` fields and `auth` methods are valid. |
| `model` | yes | Sent verbatim on every request. Never substituted. |
| `connection` | per host | Host-specific fields. Unknown fields are rejected. |
| `auth` | yes | One method the host supports. Secrets appear only as references: `credman:` (Windows Credential Manager), `dpapi:` (DPAPI-encrypted file) or `env:` (personal and developer use only). |
| `network` | no | `proxy`: `system`, `none` or a proxy URL without credentials. `tls_trust`: `os` (the Windows certificate store, needed behind TLS inspection) or `bundled`. |
| `request` | no | `timeout_seconds` (default 300, per attempt), `max_retries` (default 2, same endpoint only), `max_output_tokens` (default 64000, a ceiling not a target), optional `effort`. |
| `data_handling` | no | Declarations recorded with every request: `declared_retention`, `declared_region`, `inference_geo` (Anthropic-operated hosts only) and `approved_egress_tier` (1 = metadata, 2 = metadata and model data). |
| `display_pricing` | no | Rates for the in-app cost estimate only. If omitted, the app shows token counts without a currency figure. |
| `model_substitution` | no | Accepts only `"never"`. It exists so the rule is visible to anyone reading the file. |

There is no `fallback`, `secondary` or `endpoints` field, and the schema rejects them.

## 5. Where the active profile comes from

Resolution order. The first layer that provides a profile wins.

1. **Machine policy.** `%ProgramData%\PBICompanion\policy\endpoint-policy.json`, writable by administrators only. If it contains `managed_endpoint`, that is the endpoint, and Settings shows it read-only as *Managed by your organization*.
2. **User profile.** `%LOCALAPPDATA%\PBICompanion\endpoint.json`, written by Settings or by importing a `*.endpoint.json` file. Used only if machine policy allows user endpoints, and only if it satisfies `user_endpoint_rules`.
3. **Nothing.** AI features are off and the app offers *Plug in an endpoint*.

Environment variables never override machine policy. Developer builds may read a profile path from an environment variable when no machine policy exists.

The policy also caps what may be sent: **effective egress tier = the lowest of the policy's `max_egress_tier`, the profile's `approved_egress_tier`, and the user's current mode.** Tier definitions are in the [Enterprise Readiness Brief §4.2](../enterprise/enterprise-readiness-brief.md#42-egress-tiers-dial-1-what-may-leave-the-device).

## 6. The plug-in flow (Settings > Endpoint)

1. Choose a host preset: Anthropic API, Microsoft Foundry, Amazon Bedrock, Google Vertex AI, Claude Platform on AWS, Claude on Google Cloud, or Custom gateway. Or choose **Import endpoint file**.
2. Fill in the one to three fields the preset needs and confirm the model.
3. Authenticate: paste a key (stored in Windows Credential Manager) or **Sign in** (Entra ID through the Windows broker, AWS IAM Identity Center, or Google credentials).
4. **Test connection** runs the preflight and shows a capability card.
5. **Save.** If another endpoint was active, the app says the current conversation will not carry over, then records the change.

## 7. Preflight and capability discovery

Runs on save, on **Test connection**, and in a cheap form at startup (steps 1 to 4).

| Step | Check | Cost |
|---|---|---|
| 1 | Profile is valid against the schema | none |
| 2 | Allowed by policy: profile, provider, host, model, auth method | none |
| 3 | Credential resolvable: the secret exists, or a token is acquired silently | identity provider round trip |
| 4 | Reachable, authorized, and the model exists, checked with a token-counting request that generates nothing | one small request |
| 5 | Streaming and tool use work: a tiny streamed request offering one harmless tool | a few hundred tokens |
| 6 | Optional capabilities: image input (Studio screenshots and reference images), prompt caching (cost savings), context window (from the Models API where the host offers it, otherwise a shipped table or the profile) | a few hundred tokens |

Steps 5 and 6 run once per profile change, not on every launch.

```mermaid
stateDiagram-v2
    state "Not configured (AI off)" as NotConfigured
    state "Checking (preflight)" as Checking
    state "Ready" as Ready
    state "Ready with limits" as Limited
    state "Unavailable (AI paused)" as Unavailable
    state "Blocked by policy" as Blocked

    [*] --> NotConfigured
    NotConfigured --> Checking: endpoint plugged in or delivered by policy
    Checking --> Ready: all checks pass
    Checking --> Limited: an optional capability is missing
    Checking --> Unavailable: auth, network or a required capability fails
    Checking --> Blocked: profile not allowed by policy
    Ready --> Unavailable: request fails after same-endpoint retries
    Limited --> Unavailable: request fails after same-endpoint retries
    Unavailable --> Checking: user retries
    Blocked --> Checking: policy or profile changes
    Ready --> Checking: endpoint replaced
```

Note what is missing from the diagram: there is no edge from *Unavailable* to a different endpoint.

- **Ready with limits** disables only the features that need the missing capability, each with a reason (for example, *Studio screenshot review needs image input; this endpoint does not accept images*).
- **Required capabilities** are streaming and tool use. If either fails, the endpoint is *Unavailable*. The app never runs the agent in a degraded no-tools mode.

## 8. Runtime rules

- Every request is streamed.
- **Prompt caching:** the tool definitions and the instructions are marked for caching on every request, with a 5-minute TTL (decision log row 30). Microsoft's tool definitions alone are about 32,000 tokens.
- The configured model, always. No server-side model fallbacks, no "smaller model when busy", no switching that changes the model.
- **Retries:** same endpoint, same model, same request. Only for the retryable classes in section 9. Exponential backoff, `retry-after` honored, capped by `max_retries`.
- **Complete tool calls only.** A tool call runs only from a complete tool-use block whose input passes schema validation. A stream that ends early, or a truncated or invalid tool input, is never executed.
- **Approvals survive outages.** Writes still go through the approval gate. If the endpoint fails after the agent proposed a change, the user can still approve it, because execution is local. The app then records that the change landed and that the agent could not continue.
- **Retention-aware features.** Requests use only API features compatible with the profile's `declared_retention`. For example, when a profile declares zero data retention, the app does not use features that are not eligible for it.

## 9. Failure handling

| Class | Typical cause | Retried | User sees | Admin hint |
|---|---|---|---|---|
| `config_invalid` | Missing or invalid field | no | "Endpoint settings are incomplete: *field*." | Fix the profile. |
| `policy_blocked` | Provider, host, model or auth method not allowed | no | "Your organization doesn't allow this endpoint." | Check the policy rules. |
| `auth_failed` (401) | Expired or wrong key or token | no; one silent token refresh for sign-in methods | "Sign-in to the endpoint failed." | Credential or identity provider. |
| `permission_denied` (403) | No access to the model or deployment | no | "This account can't use *model* on this endpoint." | IAM, RBAC or deployment access. |
| `not_found` (404) | Wrong model ID form or base URL | no | "Model or endpoint not found." | Check the host's model ID format (section 3). |
| `rate_limited` (429) | Rate limit or throughput quota | yes | "The endpoint is busy (retried *N* times)." | Quotas. |
| `quota_exhausted` (400, 402, or 429 for the monthly spend cap) | Out of prepaid credit, a spend limit reached, or a billing problem | no; a spend-cap 429 first gets the SDK's usual bounded retries | "This endpoint is out of credit or over its spend limit." | Billing: add credit, or raise the limit for the endpoint's account. |
| `unavailable` (5xx, overloaded) | Provider-side problem | yes | "The endpoint is unavailable right now." | Provider status. |
| `network` | DNS, proxy, TLS inspection, connection reset | yes (connection errors) | "Can't reach the endpoint." | Proxy settings and certificate trust. |
| `timeout` | Slow response | yes | "The endpoint timed out." | `request.timeout_seconds`. |
| `request_rejected` (400) | Context too long, or a parameter this host does not support | no | A specific message, for example "This conversation is too long. Start a new chat or remove context." | Capability mismatch with the host. |
| `refusal` | The model declined (`stop_reason: refusal`) | no | "The model declined this request." | n/a |
| `output_limit` | `stop_reason: max_tokens` | no; offer **Continue** | "The response hit the output limit." | `request.max_output_tokens`. |
| `stream_interrupted` | Connection dropped mid-response | no; offer **Retry turn** | Partial text is kept and marked incomplete. No tool call runs. | n/a |

After the last attempt the turn ends cleanly. The endpoint card shows the class and the time. The user's next action is the retry.

## 10. What keeps working without the endpoint

Section numbers refer to the [feature inventory](../feature-inventory.md).

| Needs the endpoint | Works without it |
|---|---|
| Chat (§4) and the Mini messenger (§16) | Connection management (§3) |
| Health *Fix these with the agent* and *Ask for a read* (§15) | Workshop Rolodex, Focus, Compare, Apply, Reset (§6) |
| Model Skills runs (§10) | DAX editor autocomplete and diagnostics (§7) |
| Report Studio (§11) | Validation and style-guide checks (§8) |
| *Ask the agent*, *Explain change*, *Create relationship with the agent* | Preview, Compare outputs and Variables, which are local DAX queries, if policy allows local preview (§9) |
| | Session History, Undo, Action log (§12) |
| | Model map (§13) and the Relationship precheck (§14) |
| | Health scorecard and exports (§15) |

## 11. Audit events

| Event | Key fields |
|---|---|
| `endpoint.loaded` | source layer (machine policy, user, none), display name, provider, host, model, auth method, SHA-256 of the policy file |
| `endpoint.preflight` | result state, capabilities, duration |
| `endpoint.request` | call id, model, egress tier, content classes sent, input, output and cache tokens, latency, attempts, status. Never prompt text by default. |
| `endpoint.error` | failure class, HTTP status, retryable, attempt number |
| `endpoint.changed` | previous and new display name, provider and model; who or what changed it; whether the conversation was reset |
| `endpoint.blocked_by_policy` | the rule that blocked it |

## 12. Open items

- [D-01](../brainstorm/open-questions.md#d-01): Claude on any host, or any LLM.
- [D-02](../brainstorm/open-questions.md#d-02): same-endpoint model fallback on refusal.
- [D-13](../brainstorm/open-questions.md#d-13): keyless first-party auth through workload identity federation.
- [D-16](../brainstorm/open-questions.md#d-16): saved endpoint profiles for developer builds.
