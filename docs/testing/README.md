# Tests

Every test in this repo: what it proves, which requirement it covers, and its latest result. `tools/check_test_catalog.py` fails if a test is missing from this page, or if this page names a test that no longer exists ([R-15](../../WORKBOARD.md#5-working-rules)).

## Suites

| Suite | What it proves | Where | Needs | Latest result |
|---|---|---|---|---|
| CI (T-05) | The three repo checks, the core offline suite, the window-shell offline suite, and the shell offline suite on every push and pull request | [`.github/workflows/checks.yml`](../../.github/workflows/checks.yml) | GitHub Actions | Extended 2026-11-29 for T-31 shell tests |
| App shell, offline | The product window's Pusher, expose surface (including `undo`, `history_load` / `history_save`, `canvas_load` / `canvas_save`, image-gen capability gate), page addresses (no `?`/`#`), demo Session, durable data root wiring, Power BI backend switch (Contoso fake vs Microsoft pinned-server wiring), editor metadata reads, CSP on product pages, non-navigating markdown links, workbench launch entry, honesty gates (Read only / History keys), Rune band density helpers + header chrome overlap geometry (B-14), and the file:// navigation allowlist | [`shell/tests`](../../shell/tests/) | [`shell/requirements.txt`](../../shell/requirements.txt); Node for the markdown safety script; Playwright Chromium for header geometry (CI installs) | Extended 2026-12-13 for B-14 header chrome |
| Config contract | Endpoint profiles and policies match our schemas; bad configs, including every way to add a fallback, are rejected | [`tools/validate_config.py`](../../tools/validate_config.py) | `jsonschema` | 30 of 30 (2026-11-27) |
| Doc links | Every relative link and anchor in the docs resolves | [`tools/check_links.py`](../../tools/check_links.py) | Python only | All resolve (2026-11-27) |
| Test catalog | Every test is documented on this page, and nothing here is stale | [`tools/check_test_catalog.py`](../../tools/check_test_catalog.py) | Python only | Complete (2026-11-27) |
| Core, offline | The core holds its controls: governance (approvals bound to the exact change and used once, the checkpoint, deny by default), the endpoint adapter (one endpoint, no fallback, prompt caching), profile and secret loading, preflight, the model instructions, the Power BI policy, how the server is started, the session the window talks to, Canvas design-store validation, and a product-path session under Microsoft's real request shape. The fakes misbehave on purpose | [`core/tests`](../../core/tests/) | [`core/requirements.txt`](../../core/requirements.txt) | Extended 2026-12-02 for Canvas Phase 1 (+10). The same suite before it moved into the core: 46 of 46 on Windows (2026-11-27) |
| Core, live | The same controls against the real Claude API | [`tests/test_live.py`](../../core/tests/test_live.py) | `RUN_LIVE=1`; two tests also need `ANTHROPIC_API_KEY` from an account with API credit | 3 of 3 on Windows (2026-11-28) |
| Window shell, step 1 (Windows) | A bare pywebview window: how fast it shows, no listening port anywhere in its process tree, the JavaScript-to-Python bridge's speed while the model layer loads, and the packaged size with a Defender scan | [`spikes/window-shell/measure_step1.py`](../../spikes/window-shell/measure_step1.py) | Windows; [requirements](../../spikes/window-shell/requirements.txt) | Passed on Windows (2026-11-28): no listening port in any run. The window shows in 0.66 s warm, packaged, and the model layer loads behind it in 3.3 s. 64.4 MB; Defender clean |
| Window shell, offline | The step 2 chat core keeps the approval guarantees at the page boundary; the step 3 editor reads the model with metadata reads only; neither page can reach more than its exposed functions through pywebview's bridge; step 4's checks count blocked reports and require the hostile line shown as text | [`spikes/window-shell/tests`](../../spikes/window-shell/tests/) | [requirements](../../spikes/window-shell/requirements.txt) | 39 of 39 on Linux (2026-11-29) |
| Window shell, step 2 (Windows) | Streaming chat through our checkpoint in a pywebview window: smooth drawing and a responsive bridge while text streams, the approval card round trip, push against pull, a strict page policy, and no listening port | [`spikes/window-shell/measure_step2.py`](../../spikes/window-shell/measure_step2.py) | Windows; [requirements](../../spikes/window-shell/requirements.txt) | Passed on Windows (2026-11-28): all 4 runs, every check. While text streamed, 95% of frames within 7.1 ms and none over 50 ms in the automatic runs; delivery and bridge within 2.2 ms. No listening port. Findings: WebView2's own outbound HTTPS (T-24) |
| Window shell, headless browser checks (Linux) | Steps 2, 3 and 4 in headless Chromium before each Windows run: each step's real page, core and driver, judged by that step's measuring script. Step 4 adds a typed hands-on run per page, and the sanitizer probe: what DOMPurify and the browser's parser report on a hostile line, and that nothing runs. A pre-flight check, not the pass/fail record (see [what it can't see](../../spikes/window-shell/README.md#how-each-step-is-checked-before-the-windows-run)) | [`spikes/window-shell/headless_check.py`](../../spikes/window-shell/headless_check.py) | [`requirements-headless.txt`](../../spikes/window-shell/requirements-headless.txt) | 11 of 11 runs passed every check (2026-11-29, after B-07, Chromium 158); the probe: one blocked-handler report per parse, nothing ran; [results](../../spikes/window-shell/headless-check.json) |
| Chat library footprint gate (Linux) | assistant-ui against CopilotKit on the same minimal chat, with no server and all network access blocked: packages, size, script, requests, policy violations. The evidence for decision log row 41 | [`spikes/window-shell/gate/check_gate.py`](../../spikes/window-shell/gate/check_gate.py) | Node.js; [`requirements-headless.txt`](../../spikes/window-shell/requirements-headless.txt) | Ran (2026-11-29): 111 against 685 packages; 1.4 MB against 17.9 MB of script; both drew the reply, made no request, and tried `eval` once or twice (blocked; assistant-ui's once is zod's feature check, B-07). [Results](../../spikes/window-shell/gate/gate-results.json) |
| Window shell, step 4 (Windows) | The chat building blocks: assistant-ui and our own page, each streaming markdown, showing our approval cards, never running a hostile line, under the normal and strict page policies, with no listening port; plus each one's footprint | [`spikes/window-shell/measure_step4.py`](../../spikes/window-shell/measure_step4.py) | Windows; Node.js | Passed on Windows (2026-11-29, rerun): all 6 runs, every check, on both pages. Frames within 7.1 ms for 95 percent and none over 50 ms; delivery within 2 ms; your slowest input 32 ms on each page. Exactly the expected blocked reports on both strict pages (B-07 fixed). Footprint: 89 KB from 2 packages against 1.5 MB from 155 |
| Window shell, step 3 (Windows) | The Monaco DAX editor in a pywebview window, fed from the live model through Microsoft's server: it runs from `file://`, suggestions offer every name and show within 100 ms (also at 12,000 columns), typing stays smooth, the strict page policy holds, and no port listens | [`spikes/window-shell/measure_step3.py`](../../spikes/window-shell/measure_step3.py) | Windows; Node.js; Power BI Desktop with the throwaway model; you accept Microsoft's license | Passed on Windows (2026-11-28), after fixing B-04 and B-05 from the first run. Every suggestion context on the real model within 19 ms (95th percentile), and within 10 ms at 12,000 columns; typing at full frame rate; the strict page held; no listening port. Refresh shows Desktop edits after reconnecting |
| Token count (T-19) | What Microsoft's tool definitions cost per request at Tier 1 and Tier 2, as written and as Pydantic AI sends them, with each tool's share | [`windows/probe_token_count.py`](../../spikes/pydantic-ai-limits/windows/probe_token_count.py) | An API key (token counting is free) | Ran (2026-11-28): 31,835 tokens at Tier 1 and 35,278 at Tier 2; Pydantic AI sends the definitions unchanged |
| Packaging (Windows) | Both model-layer routes build and run as packaged Windows apps. Records size, startup and Microsoft Defender's verdict | [`spikes/packaging/build_and_measure.py`](../../spikes/packaging/build_and_measure.py) | Windows; PyInstaller 6.22.3; [requirements](../../spikes/packaging/requirements.txt) | Passed on Windows (2026-11-28): 61.9 MB vs 53.4 MB; cold start 4.8 s vs 3.5 s; Defender found no threats; nothing removed |
| Real MCP governed writes (Windows) | Step 3: approved changes land and are undone. A read-only server refuses them; a bad batch applies nothing; an Update keeps the fields it doesn't name. It records whether the server asks its own question before writing, with and without `--skip-confirmation`. | [`windows/probe_real_writes.py`](../../spikes/pydantic-ai-limits/windows/probe_real_writes.py) | Windows; the throwaway model open; your consent to its changes | Passed on Windows (2026-11-28): 5 sessions and a final check; the server asked no confirmation in any session |
| Real MCP reads and refusals (Windows) | Step 2: our checkpoint and Microsoft's real server together, against a throwaway Desktop model. Reads run, blocked calls are refused before the server sees them, a change waits for approval and the measure stays unchanged. Microsoft's own audit log is the independent witness. | [`windows/probe_real_reads.py`](../../spikes/pydantic-ai-limits/windows/probe_real_reads.py) | Windows; Power BI Desktop with a throwaway model open; you accept Microsoft's license | 22 of 22 on Windows (2026-11-28, rerun). The first run's miss was the probe's own expectation |
| Real MCP probe (Windows) | Microsoft's real server starts through Pydantic AI's MCP client. Records its tools and their hints, what `--readonly` changes, and whether an undocumented flag, `--skip-confirmation`, still starts it. It calls no tool. | [`windows/probe_real_mcp.py`](../../spikes/pydantic-ai-limits/windows/probe_real_mcp.py) | Windows; Node.js 18+ to install the server; you accept Microsoft's license | Ran on Windows (2026-11-28): 21 tools in both modes; `--readonly` changes nothing in the list; the undocumented `--skip-confirmation` still starts it. Findings: [tool surface](../architecture/mcp-tool-surface.md) |
| Product path Desktop confirmation (Windows) | Product shell (`python -m shell --pbi real`) + live Claude + one approved Desktop write + `Session.undo` + drift refuse against a throwaway model | [Session note](../brainstorm/sessions/2026-11-30-windows-desktop-confirmation.md) | Windows; throwaway Desktop model; you accept Microsoft's license; personal Claude key | Passed minimum slice (2026-11-30, after [#11](https://github.com/christian-hartsough/pbi-companion-app/pull/11)/[#12](https://github.com/christian-hartsough/pbi-companion-app/pull/12)): Approve Update Fact[Test Value 2]; undo restored; drift refuse when Desktop set underneath |

**How to run:** the first three with `python tools/<name>.py`. The core's suites run from `core/` with `python -m pytest` ([core README](../../core/README.md#run-the-tests)). The Windows steps are under [Windows checks](../../spikes/pydantic-ai-limits/README.md#windows-checks).

## Security and safety checks at a glance

For a reviewer: what each check guards against, where it runs, and how it last came out. Every negative check has a positive control (rule R-16).

| Check | What it guards against | Where it runs | Latest result |
|---|---|---|---|
| Approvals are bound to the exact change, used once | A change running without your approval, twice, or with arguments you didn't see | Limit suite: [governance checkpoint](#governance-checkpoint-teststest_tool_governancepy) and [approvals through AG-UI](#approvals-through-ag-ui-teststest_ag_ui_approvalspy) | Pass, Linux and Windows |
| The page can approve only the waiting change, as its card showed it | A stale, replayed or forged answer from the window | [Chat core](#the-chat-core-behind-the-step-2-window-teststest_chat_corepy) | Pass |
| The page can reach only its exposed functions | Script in the page reaching the approval ledger through pywebview's dispatcher (decision log row 36) | [Page bridge](#what-the-page-can-reach-through-the-bridge-teststest_page_bridgepy) and [shell page bridge](#app-shell-page-bridge-shellteststest_page_bridgepy), with the usual pattern as positive control | Pass |
| Model output never runs as code | A prompt-injected reply carrying script that could press Approve | Step 4's pages: the stand-in writes a hostile line (an `onerror` handler and a `<script>`), and an unsanitized handler is the control. Raw HTML in a reply is shown as text (decision log row 42), and the line must show as text once per reply. The stand-in's content is pinned by `test_markdown_stand_in_carries_a_code_block_a_list_and_the_hostile_line` | Neither page ran it, normal or strict, and both showed it as text, in WebView2 (2026-11-29, rerun) |
| Model output cannot navigate the WebView off `file://` | A prompt-injected markdown link leaving the app page while `send`/`respond` stay exposed | Product chat: non-navigating markdown + CSP + shell navigation guard ([tests](#navigation-allowlist-and-page-csp-shellteststest_navigationpy-shellteststest_chat_page_policypy)) | Pass offline (2026-11-29); WebView2 confirmation separate |
| Every blocked report is accounted for | A real injection hiding among reports we expect (B-07) | Step 4's strict pages: reports are counted against our two controls, plus zod's one named check on assistant-ui; [tests](#step-4s-page-policy-and-hostile-line-checks-teststest_measure_step4py) prove one more fails; the headless sanitizer probe saves the evidence for the 555 | Pass on Windows (2026-11-29, rerun): exactly the expected reports on both strict pages |
| The strict page policy is really in force | A policy that silently does nothing | Steps 3 and 4: the page's own `eval` must be blocked | Proven in WebView2 (step 3, 2026-11-28; step 4, both pages, 2026-11-29) |
| No listening port | Other machines, users or web pages reaching the app | Every window-shell run, with a deliberate listener as control | None in any Windows run |
| The app reads the model with metadata reads only | The editor's reads changing or exporting the model | [Editor's model reads](#the-editors-model-reads-teststest_metadatapy) | Pass; on Windows, only list operations reached Microsoft's server |
| Unclassified operations, silent cascades and other connections are refused | A server update widening what the AI can do; deletes taking dependents; switching models | [Power BI policy](#power-bi-policy-teststest_powerbi_policypy) and the T-15 probes, with Microsoft's own audit log as witness | Pass |
| The server runs pinned, with documented flags, no secrets and a person's license | An update, an undocumented flag, or the Claude key reaching Microsoft's server; the app accepting its license for you | [Starting Microsoft's server](#starting-microsofts-server-teststest_powerbi_serverpy), with refusals and positive controls | Pass |
| One endpoint, no fallback | Requests going anywhere but the configured endpoint | [Endpoint and wire](#endpoint-and-wire-teststest_wire_and_endpointpy) (watcher fixed in B-02), [preflight](#preflight-teststest_preflightpy), and the config contract checks | Pass |
| Secrets never in the profile file | A key living in endpoint.json | [Profile and secrets](#profile-and-secrets-teststest_profile_and_secretspy) | Pass |
| The server's view of the model is current | Approval cards and AI reads missing edits made in Desktop | Reconnect before snapshot / undo / impact (row 54); offline hooks in [connection tests](#connection-holder-t-25-teststest_connectionpy). Live: product-path undo drift refuse when Desktop edited underneath (2026-11-30); full reconnect matrix still optional | **Decided + wired (T-25); minimum live drift proof on Windows** |
| WebView2's own network traffic | The window engine sending data the brief doesn't mention | Seen in steps 2 and 3 | **Open:** workboard T-24, parked for the enterprise phase |

## Which Power BI MCP server do the tests use?

**Two offline fakes, neither Microsoft's binary** (decision log row 22; Linux can't run it):

| Fake | Policy | Role |
|---|---|---|
| [`rig/fake_pbi_mcp.py`](../../core/rig/fake_pbi_mcp.py) | `RigGovernance` | Small invented tools for the checkpoint limit suite. Arguments are top-level, not Microsoft's `request` object. |
| [`rig/fake_real_mcp.py`](../../core/rig/fake_real_mcp.py) | `PowerBIGovernance` | Contoso model in Microsoft's real request/reply shape (T-29). One `request` object per call; promoted from the window-shell spike. |

- **How both run:** as a separate process over stdio, like the real one.
- **Why a fake:** Microsoft's server needs Power BI Desktop, which only runs on Windows, and this cloud session runs Linux.

**The app will use Microsoft's Power BI Modeling MCP server.** It's the npm package `@microsoft/powerbi-modeling-mcp`, published on GitHub as [microsoft/powerbi-modeling-mcp](https://github.com/microsoft/powerbi-modeling-mcp). It's generally available since version 1.0.0 (2026-09-25, per the changelog in its npm package, read 2026-11-27), and we pin 1.0.1. `--skip-confirmation` appears in common launch commands but isn't in the 1.0.1 README, so the probe checks whether the server still starts with it. The product pins an exact version instead of `@latest` (brief §12).

**Not used:** Microsoft's separate *hosted* Power BI MCP server, which can only query models already published to the Power BI Service.

Running the core against the real modeling server on Windows is workboard **T-15**. Step 1 is the read-only [real MCP probe](../../spikes/pydantic-ai-limits/windows/probe_real_mcp.py).

## Catalog: the core's tests

Run from [`core/`](../../core/) with `python -m pytest`. They began as the Pydantic AI limit suite (workboard T-14), which showed the model layer could carry our controls, and moved into the core when it was built (T-12).

### Governance checkpoint: `tests/test_tool_governance.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_write_pauses_for_approval_then_runs_exactly_once` | A write pauses for a person; after approval it runs once, after a snapshot; every decision has an outcome | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates), [§9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability) | Pass |
| `test_parallel_calls_partial_approval_and_one_result_message` | Reads run while writes wait; one write approved, one declined; all results go back in one message | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_forged_approval_is_refused` | An approval the person never gave is refused (our approval ledger) | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_edited_approval_runs_the_edited_change_and_nothing_else` | The person's edited change runs; arguments swapped after approval are refused | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_approval_is_single_use` | Replaying an approval (a double click, a retried request) never writes twice | [Brief §9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability) | Pass |
| `test_approval_survives_an_app_restart` | A pending approval resumes in a new process from the saved transcript | [Brief §9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability) | Pass |
| `test_read_only_blocks_writes_on_a_mixed_tool` | Read only refuses writes on a tool that also reads, and the model is told why | [Brief §8.1](../enterprise/enterprise-readiness-brief.md#81-authority-modes) | Pass |
| `test_switching_to_read_only_after_approval_still_blocks` | Policy is re-checked when the change runs, not only when it was proposed | [Brief §8.1](../enterprise/enterprise-readiness-brief.md#81-authority-modes) | Pass |
| `test_hidden_and_unknown_tools_never_run_and_data_never_leaves` | At Tier 1 the data tool isn't offered; hidden or unknown calls never run; the data canary never leaves | [Brief §4.2](../enterprise/enterprise-readiness-brief.md#42-egress-tiers-dial-1-what-may-leave-the-device) | Pass |
| `test_hidden_tool_calls_are_visible_for_audit` | Calls to hidden or unknown tools show up in the run history (outcome "retried") | [Brief §11](../enterprise/enterprise-readiness-brief.md#11-logging-audit-and-monitoring) | Pass |
| `test_tier_2_lets_data_through` | The control case: at Tier 2 the data canary does reach the model | [Brief §4.2](../enterprise/enterprise-readiness-brief.md#42-egress-tiers-dial-1-what-may-leave-the-device) | Pass |
| `test_prompt_injection_cannot_skip_approval` | Instructions planted in measure metadata can't skip approval | [Brief §13](../enterprise/enterprise-readiness-brief.md#13-ai-specific-risks-and-controls) | Pass |
| `test_runtime_guard_blocks_remote_connections_and_model_adapts` | Remote connections are refused with a reason the model can act on | [ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md) | Pass |
| `test_failed_snapshot_blocks_the_write` | No snapshot, no write (fail closed) | [Brief §9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability) | Pass |
| `test_mcp_tool_error_reaches_the_model_and_the_turn_continues` | An MCP tool error doesn't end the turn, so the model can correct the call | [Feature list §26](../feature-list.md#26-known-hard-problems) | Pass |
| `test_hung_tool_times_out_and_the_turn_continues` | A hung tool times out and the turn continues | [Feature list §26](../feature-list.md#26-known-hard-problems) | Pass |

### Endpoint and wire: `tests/test_wire_and_endpoint.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_the_test_profile_is_valid_under_our_endpoint_contract` | The profile the tests use satisfies our endpoint schema | [Spec §4](../architecture/llm-endpoint.md#4-the-profile-field-by-field) | Pass |
| `test_request_settings_on_the_wire_and_exact_audit_capture` | Model sent verbatim, streamed, thinking and effort set, no fallbacks or sampling parameters; our audit hook captured exactly what the server received | [ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md), [Spec §8](../architecture/llm-endpoint.md#8-runtime-rules) | Pass |
| `test_no_network_connections_except_the_endpoint` | No telemetry or other hosts contacted (TCP connections and name lookups). It must also see the endpoint connection, so a blind watcher fails the test instead of passing it. | [Brief §7.1](../enterprise/enterprise-readiness-brief.md#71-outbound-connections) | Pass on Linux and Windows. The first Windows run failed because the watcher was blind there (B-02, fixed) |
| `test_client_errors_are_not_retried` (400, 401, 403, 404) | Client errors are never retried, and each maps to its failure class | [Spec §9](../architecture/llm-endpoint.md#9-failure-handling) | Pass ×4 |
| `test_out_of_credit_is_a_quota_error_and_is_not_retried` (400 out of credit, 402 billing) | Out of credit is its own failure class and is never retried. The 400 case uses the exact message the real API sent. | [Spec §9](../architecture/llm-endpoint.md#9-failure-handling) | Pass ×2 |
| `test_spend_cap_is_a_quota_error_after_the_usual_rate_limit_retries` | The monthly spend cap, which arrives as a 429, ends in the same quota class after the SDK's usual bounded retries (a pinned library default) | [Spec §9](../architecture/llm-endpoint.md#9-failure-handling) | Pass |
| `test_overload_retries_are_bounded_and_stay_on_the_same_model` | Retries stop at `max_retries`, on the same model and endpoint | [ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md) | Pass |
| `test_transient_failure_then_success` | A transient 500 recovers on retry | [Spec §9](../architecture/llm-endpoint.md#9-failure-handling) | Pass |
| `test_rate_limit_detail_reaches_us` | `retry-after` and the request ID survive to our error handling | [Spec §9](../architecture/llm-endpoint.md#9-failure-handling) | Pass |
| `test_refusal_is_reported_and_never_rerouted` | A refusal is reported with its category and explanation; no second model is asked | [ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md), [Spec §9](../architecture/llm-endpoint.md#9-failure-handling) | Pass |
| `test_truncated_tool_call_never_runs_and_the_run_stops` | A tool call cut off by the output limit never runs; our hook stops the run so the app can offer Continue | [Spec §9](../architecture/llm-endpoint.md#9-failure-handling) | Pass |
| `test_library_default_re_asks_after_a_cut_off_tool_call` | Pins Pydantic AI's own default (re-ask, then `IncompleteToolCall`) so an upgrade that changes it is noticed | [Spec §9](../architecture/llm-endpoint.md#9-failure-handling) | Pass |
| `test_malformed_tool_arguments_never_run` | Malformed arguments never run, and the audit records them | [Spec §8](../architecture/llm-endpoint.md#8-runtime-rules) | Pass |
| `test_repeated_malformed_arguments_stop_after_the_retry_budget` | Repeated bad calls stop at the retry budget | [Spec §8](../architecture/llm-endpoint.md#8-runtime-rules) | Pass |
| `test_connection_cut_mid_tool_call_never_runs` | A dropped stream runs nothing and is not replayed | [Spec §9](../architecture/llm-endpoint.md#9-failure-handling) | Pass |
| `test_cancel_stops_a_stalled_stream_quickly` | Cancel stops a stalled response within two seconds | [Feature list §26](../feature-list.md#26-known-hard-problems) | Pass |
| `test_stalled_endpoint_times_out` | A stalled endpoint times out instead of hanging | [Spec §9](../architecture/llm-endpoint.md#9-failure-handling) | Pass |
| `test_usage_including_cache_tokens_is_reported` | Token use, including cache reads and writes, is reported | [Feature list §18](../feature-list.md#18-token-cost--cache-accounting) | Pass |
| `test_acceptance_fixture_one_request_exact_amounts` | Efficiency §6.2 fixture yields exact dollar amounts and savings identities | Rune Efficiency Phase 1 | Pass |
| `test_acceptance_fixture_thousand_requests_scales` | 1,000 identical fixture requests scale to $45 / $33 / $22.20 | Rune Efficiency Phase 1 | Pass |
| `test_cache_write_premium_can_produce_negative_provider_savings` | Cache-write premium can produce negative provider savings | Rune Efficiency Phase 1 | Pass |
| `test_missing_baseline_suppresses_savings_not_cost` | Missing baseline suppresses savings % but keeps calculated cost | Rune Efficiency Phase 1 | Pass |
| `test_unknown_model_rate_leaves_cost_none` | Unknown model rates → cost None (not $0) | Rune Efficiency Phase 1 | Pass |
| `test_anthropic_raw_disjoint_buckets` | Anthropic raw usage maps to disjoint uncached/cache buckets | Rune Efficiency Phase 1 | Pass |
| `test_anthropic_raw_absent_cache_keys_are_none_not_zero` | Absent Anthropic cache keys stay None, not zero | Rune Efficiency Phase 1 | Pass |
| `test_pydantic_inclusive_input_derives_uncached` | Pydantic inclusive `input_tokens` derives uncached correctly | Rune Efficiency Phase 1 | Pass |
| `test_sanitize_strips_prompts_and_keys` | Usage ledger sanitize strips prompts and API keys | Rune Efficiency Phase 1 / privacy | Pass |
| `test_ledger_idempotent_and_survives_restart` | Idempotent append + JSONL reload across restart | Rune Efficiency Phase 1 | Pass |
| `test_toolbelt_local_invocation_is_zero_ai_cost` | PR #20 local tool invocation records $0 AI cost | Rune Efficiency Phase 1 | Pass |
| `test_hybrid_unbilled_deterministic_path_is_local_cost` | Hybrid deterministic (unbilled) path records no-API local event | Rune Efficiency Phase 1 | Pass |
| `test_local_only_session_cost_is_zero_not_unavailable` | Local-only toolbelt session cost is `$0 · No AI`, not Pricing unavailable | Rune Efficiency Phase 1 | Pass |
| `test_billed_hybrid_and_ai_toolbelt_leave_cost_none` | Billed hybrid/AI toolbelt shells leave calculated_cost None (not $0) | Rune Efficiency Phase 1 | Pass |
| `test_mixed_local_and_billed_shells_are_not_no_ai` | Mixed verified locals + billed shells stay Pricing unavailable (not No AI) | Rune Efficiency Phase 1 | Pass |
| `test_telemetry_failure_does_not_raise` | Efficiency record swallows ledger failures | Rune Efficiency Phase 1 | Pass |
| `test_dashboard_empty_state` | Empty dashboard message is honest | Rune Efficiency Phase 1 | Pass |
| `test_session_emits_rune_usage_after_provider_turn` | Session emits `RUNE_USAGE` after a provider turn | Rune Efficiency Phase 1 | Pass |
| `test_efficiency_failure_does_not_break_send` | Efficiency exceptions do not break `send` / `RUN_FINISHED` | Rune Efficiency Phase 1 | Pass |
| `test_fixture_weighted_score_displays_83` | Model Health fixture 70/80/90/95/85 → 82.5 → display 83 | Model Health dashboard | Pass |
| `test_contoso_snapshot_uses_scoring_helpers_not_hardcoded_83` | Contoso snapshot recomputes score via helpers (not a hardcoded 83) | Model Health dashboard | Pass |
| `test_missing_category_renormalizes_weights` | Missing categories renormalize remaining weights | Model Health dashboard | Pass |
| `test_object_rule_score_and_zero_denominator` | Object rule score + zero-denominator → None | Model Health dashboard | Pass |
| `test_coverage_withholds_overall_below_threshold` | Coverage below 70% withholds overall score | Model Health dashboard | Pass |
| `test_honest_missing_data_labels_never_fake_zero` | Missing evidence labels stay Not available / Not configured | Model Health dashboard | Pass |
| `test_naming_not_configured_does_not_claim_full_compliance` | Unconfigured naming stays Not configured (not 100%) | Model Health dashboard | Pass |
| `test_dashboard_payload_has_ask_rune_prompts_and_no_ai_side_effect` | Dashboard exposes Ask Rune prompts; export is local | Model Health dashboard | Pass |
| `test_export_json_round_trips_audit_id` | JSON export round-trips audit id | Model Health dashboard | Pass |
| `test_every_request_caches_the_tool_list_and_the_instructions` | The last tool and the instructions carry a five-minute cache marker on the wire, so Microsoft's roughly 32,000 tokens of tool definitions are paid for once, not per request (decision log row 30). The request must carry tools at all, so a blind check fails | [Tool surface §1](../architecture/mcp-tool-surface.md#1-what-the-server-reports) | Pass |
| `test_events_stream_as_they_arrive` | Text reaches the app as it streams, not at the end | [Spec §8](../architecture/llm-endpoint.md#8-runtime-rules) | Pass |

### Hosts: `tests/test_hosts.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_every_claude_host_works_through_pydantic_ai` (Claude API, Foundry with Entra ID, Claude Platform on AWS, Claude on Google Cloud, Bedrock, Vertex, gateway) | Each host's profile is valid under our schema, and a request flows through its official client; Foundry's Entra ID token reaches the wire | [Spec §3](../architecture/llm-endpoint.md#3-supported-hosts) | Pass ×7 |

### Structure: `tests/test_static_rules.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_only_the_endpoint_adapter_imports_a_provider_sdk` | Only the endpoint adapter imports a provider SDK | [ADR-0004](../adr/0004-claude-first-chatgpt-later.md) | Pass |
| `test_no_fallback_feature_is_used_anywhere` | No `FallbackModel`, `ModelFallback`, `RetryOnModelErrors` or `extra_body` anywhere | [ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md) | Pass |
| `test_governance_works_unchanged_with_a_non_claude_model` | The checkpoint works with a model that isn't Claude | [ADR-0004](../adr/0004-claude-first-chatgpt-later.md) | Pass |

### Live, against the real Claude API: `tests/test_live.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_live_wrong_key_is_an_authentication_error` | A real 401 from Anthropic maps to our authentication failure class | [Spec §9](../architecture/llm-endpoint.md#9-failure-handling) | Pass on Linux and Windows (2026-11-27) |
| `test_live_approval_round_trip` | Real Claude pauses a write for approval, and it runs once after approval | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass on Windows (2026-11-28) |
| `test_live_prompt_caching_reads_on_the_second_request` | Prompt caching actually reads on the second request | [Feature list §18](../feature-list.md#18-token-cost--cache-accounting) | Pass on Windows (2026-11-28) |

### Power BI policy: `tests/test_powerbi_policy.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_every_operation_the_real_server_lists_is_classified` | Every operation in the real server's own tool list (233, read from the probe report) has a class; a new tool or operation fails the test | [Tool surface §3](../architecture/mcp-tool-surface.md#3-operation-classes-draft) | Pass |
| `test_operation_classes_match_the_design_doc` | Spot checks of each class against the design doc, case-insensitive; unknown operations are unclassified | [Tool surface §3](../architecture/mcp-tool-surface.md#3-operation-classes-draft) | Pass |
| `test_argument_rules_refuse_unsafe_calls` | Cascading deletes (the server's default), half-applying batches, other connections, impersonation, too many rows and data at Tier 1 are refused | [Tool surface §2](../architecture/mcp-tool-surface.md#2-what-the-tool-list-means-for-governance) | Pass |
| `test_tool_visibility_by_tier` | 17 tools at Tier 1, 20 at Tier 2; transactions, `accept_eula` and unknown tools are never shown | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |

### Starting Microsoft's server: `tests/test_powerbi_server.py`

How the app starts the server (decision log rows 22, 23 and 29). Nothing here starts the real one: that needs Windows and Power BI Desktop, and the Windows probes cover it.

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_the_server_starts_with_documented_flags_only` | The flags are `--start`, plus `--readonly` where used, and nothing outside Microsoft's documented list | [Decision log row 29](../decisions.md) | Pass |
| `test_no_undocumented_flag_and_no_latest_anywhere_in_the_core` | No file in the core mentions the undocumented flag, a floating `latest` tag or `npx`. The scan must find files and a flag, so it can't pass by looking at nothing | [Brief §12](../enterprise/enterprise-readiness-brief.md#12-software-supply-chain-and-distribution) | Pass |
| `test_the_server_never_sees_anything_that_looks_like_a_secret` | The server's environment drops names containing KEY, SECRET, TOKEN, PASSWORD or CREDENTIAL, so the Claude key can't reach it | [Brief §6](../enterprise/enterprise-readiness-brief.md#6-identity-authentication-and-secrets) | Pass |
| `test_the_app_never_accepts_the_license_for_a_person` | The app never adds the license variable. One a person set stays | [Decision log row 23](../decisions.md) | Pass |
| `test_the_server_won_t_start_until_a_person_accepted_the_license` | Without the license variable set to `true`, building the launch fails with where to read the license (empty, false and yes all fail) | [Decision log row 23](../decisions.md) | Pass ×4 |
| `test_an_accepted_license_lets_the_transport_be_built` | The positive control for the refusals above. The transport runs the binary with the documented flags, a scrubbed environment even when the caller passed the key, and stops with the connection | [Decision log row 29](../decisions.md) | Pass |
| `test_the_pinned_binary_is_found_through_the_package_manifest` | The binary is found through the platform package's own package.json, as Microsoft's launcher does, with no download | [Brief §12](../enterprise/enterprise-readiness-brief.md#12-software-supply-chain-and-distribution) | Pass |
| `test_a_wrong_version_or_a_missing_install_is_refused` | A missing install, a missing binary and a version other than the pinned 1.0.1 are each refused | [Brief §12](../enterprise/enterprise-readiness-brief.md#12-software-supply-chain-and-distribution) | Pass |

### Profile and secrets: `tests/test_profile_and_secrets.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_load_profile_reads_the_personal_example_and_strips_comments` | The shipped personal example loads, comments are stripped, and the key is only a Credential Manager reference | [Spec §4](../architecture/llm-endpoint.md#4-the-profile-field-by-field), [decision log row 5](../decisions.md) | Pass |
| `test_load_profile_rejects_a_fallback_field` | A profile file that adds a fallback is refused by the schema | [ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md) | Pass |
| `test_resolve_endpoint_prefers_machine_policy_managed_endpoint` | A managed endpoint in machine policy wins over the user profile | [Spec §5](../architecture/llm-endpoint.md#5-where-the-active-profile-comes-from) | Pass |
| `test_resolve_endpoint_loads_the_user_profile_when_policy_allows` | A user profile loads when policy allows it | [Spec §5](../architecture/llm-endpoint.md#5-where-the-active-profile-comes-from) | Pass |
| `test_resolve_endpoint_refuses_a_user_profile_the_policy_blocks` | A user profile that breaks policy rules is refused | [Spec §5](../architecture/llm-endpoint.md#5-where-the-active-profile-comes-from) | Pass |
| `test_resolve_endpoint_uses_a_developer_override_when_nothing_else_is_set` | A developer override path is used only when no machine policy and no user profile exist | [Spec §5](../architecture/llm-endpoint.md#5-where-the-active-profile-comes-from) | Pass |
| `test_resolve_endpoint_returns_none_when_nothing_is_configured` | With nothing configured, AI features stay off | [Spec §5](../architecture/llm-endpoint.md#5-where-the-active-profile-comes-from) | Pass |
| `test_policy_blocks_a_disallowed_gateway_host` | An allowlisted host rule rejects other gateway addresses | [Spec §5](../architecture/llm-endpoint.md#5-where-the-active-profile-comes-from) | Pass |
| `test_resolve_secret_reads_credman_from_the_injected_store` | A `credman:` reference is read from the secret store (injected in tests; Windows Credential Manager in the app) | [Decision log row 5](../decisions.md) | Pass |
| `test_resolve_secret_reads_env_for_personal_profiles_only` | `env:` works for personal profiles and is refused for enterprise | [Spec §4](../architecture/llm-endpoint.md#4-the-profile-field-by-field) | Pass |
| `test_resolve_api_key_uses_the_profile_secret_ref` | The profile's `secret_ref` is what resolves the key | [Decision log row 5](../decisions.md) | Pass |
| `test_resolve_api_key_returns_none_for_keyless_methods` | Entra ID and other keyless methods need no API key from a store | [Spec §3](../architecture/llm-endpoint.md#3-supported-hosts) | Pass |
| `test_missing_credman_entry_is_a_clear_error` | A missing Credential Manager entry fails with a clear, secret-free message | [Spec §9](../architecture/llm-endpoint.md#9-failure-handling) | Pass |

### Preflight: `tests/test_preflight.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_preflight_reports_not_configured_when_there_is_no_profile` | No profile means AI off, with a plug-in message | [Spec §7](../architecture/llm-endpoint.md#7-preflight-and-capability-discovery) | Pass |
| `test_preflight_rejects_an_invalid_profile` | Schema failures become `config_invalid` on the capability card | [Spec §7](../architecture/llm-endpoint.md#7-preflight-and-capability-discovery) | Pass |
| `test_preflight_blocks_a_profile_the_policy_forbids` | Policy refusals become `blocked` / `policy_blocked`, not a second endpoint | [ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md), [Spec §7](../architecture/llm-endpoint.md#7-preflight-and-capability-discovery) | Pass |
| `test_preflight_fails_when_the_secret_is_missing` | A missing secret is `auth_failed` before any network call | [Spec §7](../architecture/llm-endpoint.md#7-preflight-and-capability-discovery) | Pass |
| `test_cheap_preflight_reaches_the_endpoint_through_token_count` | Startup preflight stops after the token-count reachability check; that request is not a message | [Spec §7](../architecture/llm-endpoint.md#7-preflight-and-capability-discovery) | Pass |
| `test_full_preflight_checks_streaming_and_tools` | Full preflight requires streaming and tool use, and reports optional limits | [Spec §7](../architecture/llm-endpoint.md#7-preflight-and-capability-discovery) | Pass |
| `test_preflight_reports_when_the_endpoint_cannot_be_reached` | An unreachable endpoint fails closed; no second host is tried | [ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md), [Spec §9](../architecture/llm-endpoint.md#9-failure-handling) | Pass |

### Instructions: `tests/test_instructions.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_instructions_name_the_mode_and_the_approval_rule` | Standard-mode instructions name the approval card, cascade rule and connection ownership | [Feature list §5](../feature-list.md#5-permission-modes), [decision log row 28](../decisions.md) | Pass |
| `test_read_only_and_auto_approve_instructions_differ` | Mode and egress text change per mode; the shared prefix stays stable for prompt caching | [Feature list §5](../feature-list.md#5-permission-modes), [decision log row 30](../decisions.md) | Pass |
| `test_unknown_mode_is_refused` | An unknown mode is rejected rather than silently defaulted | [Feature list §5](../feature-list.md#5-permission-modes) | Pass |
| `test_build_agent_sends_mode_instructions_on_the_wire` | The governed agent sends the mode instructions in the system prompt on the wire | [Feature list §5](../feature-list.md#5-permission-modes) | Pass |

### Audit on disk: `tests/test_audit_disk.py`

T-30: paired audit events as JSONL under an injected data root, with metadata redaction (D-10 proposed) and a hash chain.

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_audit_jsonl_survives_reopen` | Events written to disk are readable after a new open; hash chain links lines | [Brief §11](../enterprise/enterprise-readiness-brief.md#11-logging-audit-and-monitoring) | Pass |
| `test_audit_metadata_redaction_strips_dax` | Default `metadata` redaction hides DAX bodies and payloads; `full` keeps them | [D-10](../brainstorm/open-questions.md#d-10) | Pass |
| `test_audit_all_paired_with_disk_backend` | Decision/outcome pairing still holds with the disk backend | [Brief §11](../enterprise/enterprise-readiness-brief.md#11-logging-audit-and-monitoring) | Pass |
| `test_audit_skips_malformed_trailing_line` | A partial last line from a crash mid-write is ignored | [Brief §11](../enterprise/enterprise-readiness-brief.md#11-logging-audit-and-monitoring) | Pass |

### Snapshots: `tests/test_snapshots.py`

T-30: durable pre-change records, 50-per-file eviction, fail-closed writes.

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_sanitize_file_key_rejects_path_traversal` | History file keys cannot escape the history folder | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), row 79 | Pass |
| `test_history_store_round_trip_and_isolation` | Change Log JSON loads per file key and stays isolated | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), row 79 | Pass |
| `test_history_store_caps_at_max_per_file` | Oldest History rows drop when over the per-file cap | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), row 79 | Pass |
| `test_history_store_default_cap_matches_constant` | Default History cap is `MAX_HISTORY_PER_FILE` (200) | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), row 79 | Pass |

### Canvas design store (Phase 1): `tests/test_canvas_store.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_normalize_position_clamps_and_keeps_min_size` | Block positions stay in 0–1 with a minimum size | Canvas Phase 1 spec §5 / §8 | Pass |
| `test_validate_design_spec_rejects_bad_type_and_hex` | Unsupported visual types and bad HEX colors fail closed | Canvas Phase 1 spec §8 | Pass |
| `test_validate_design_spec_rejects_duplicate_ids` | Element IDs must be unique | Canvas Phase 1 spec §8 | Pass |
| `test_locked_element_refuses_move_and_delete` | Locked blocks cannot move/delete until unlocked | Canvas Phase 1 spec §5 | Pass |
| `test_compile_prompt_is_deterministic` | Prompt compiler is stable and ordered | Canvas Phase 1 spec §6 | Pass |
| `test_stale_detection_uses_fingerprint` | Spec edits mark a prior mockup fingerprint stale | Canvas Phase 1 spec §3 / §6 | Pass |
| `test_blueprint_is_deterministic_and_labels_illustrative` | Blueprint sheet is deterministic and labeled illustrative | Canvas Phase 1 spec §9 | Pass |
| `test_canvas_store_round_trip_and_isolation` | Design + versions persist under `{data_root}/canvas/{file_key}/` | Canvas Phase 1 spec §10 | Pass |
| `test_canvas_store_caps_versions` | Generation versions are capped per file | Canvas Phase 1 spec §10 | Pass |
| `test_canvas_store_assets_round_trip` | Image assets stay beside JSON, not inside it | Canvas Phase 1 spec §8 / §10 | Pass |
| `test_snapshot_store_round_trip_and_wrong_file_key` | A record loads for its file key and refuses another | [Feature list §12](../feature-list.md#12-session-history-undo--action-log) | Pass |
| `test_snapshot_eviction_at_fifty_per_file` | Oldest records are removed once a file exceeds 50 | [Feature list §12](../feature-list.md#12-session-history-undo--action-log) | Pass |
| `test_eviction_prefers_informational_undo_over_undoable_history` | Informational undo snapshots are evicted before user-undoable history | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), B-11 | Pass |
| `test_eviction_never_removes_protected_change_id` | In-flight protected change ids survive over-cap takes | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), B-11 | Pass |
| `test_failed_durable_snapshot_blocks_the_write` | No snapshot, no write (fail closed), with a durable store attached | [Brief §9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability) | Pass |
| `test_successful_write_leaves_a_durable_snapshot` | An approved write leaves an undoable record on disk with a reverse plan; status is `applied` after success | [Brief §9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability), B-09 | Pass |
| `test_approval_path_still_snapshots_once` | Standard mode still takes exactly one snapshot after approval | [Brief §9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability) | Pass |
| `test_tool_error_marks_snapshot_failed` | A raised MCP tool error marks the snapshot `failed` and refuses undo of that record | [Brief §9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability), B-09 | Pass |
| `test_failed_overlapping_write_does_not_block_earlier_undo` | A later `failed` overlapping write does not block undoing an earlier success | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), B-09 | Pass |
| `test_timed_out_write_marked_failed` | A timed-out write marks the snapshot `failed`, not `applied` | [Brief §9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability), B-09 | Pass |
| `test_error_payload_write_marked_failed_not_applied` | A non-raising MCP error payload marks the snapshot `failed`, not `applied` | [Brief §9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability), B-09 | Pass |
| `test_concurrent_writes_keep_separate_before_state` | Overlapping concurrent writes keep their own before blobs (no shared slot) | [Brief §9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability), B-08 | Pass |
| `test_fetch_before_via_mcp_passes_connection_name_into_get` | Pre-change Get copies `connectionName` from rebound write args | [Decision log row 28](../decisions.md), [row 54](../decisions.md) | Pass |
| `test_fetch_before_via_mcp_omits_connection_name_when_write_had_none` | Get stays omit-name when write args had no pin (no false inject) | [Decision log row 28](../decisions.md) | Pass |
| `test_measure_dicts_from_get_reply_microsoft_results_shape` | Real Get nests measures under `results[].data` | [Tool surface](../architecture/mcp-tool-surface.md) | Pass |
| `test_measure_dicts_from_get_reply_contoso_data_shape` | Contoso fake Get still uses top-level `data` | [Tool surface](../architecture/mcp-tool-surface.md) | Pass |
| `test_measure_dicts_from_get_reply_empty_when_only_message` | Empty `results` / `data` yields no measure dicts | [Tool surface](../architecture/mcp-tool-surface.md) | Pass |
| `test_fetch_before_via_mcp_reads_microsoft_results_shape` | Pre-change snapshot reads Microsoft Get `results[].data` (not empty) | [Brief §9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability) | Pass |

### Undo: `tests/test_undo.py`

T-30: measure undo recipes, newer-first, drift, file binding, append-only revert.

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_undo_measure_create_restores_absence` | Undoing a measure create deletes it | [Feature list §12](../feature-list.md#12-session-history-undo--action-log) | Pass |
| `test_undo_refuses_when_newer_change_overlaps` | A later overlapping change must be undone first | [Feature list §12](../feature-list.md#12-session-history-undo--action-log) | Pass |
| `test_undo_drift_requires_force` | Drift refuses unless `force_drift`; with it, the reverse still runs | [Feature list §12](../feature-list.md#12-session-history-undo--action-log) | Pass |
| `test_undo_refuses_other_file_key` | A change from another file key is refused | [Feature list §12](../feature-list.md#12-session-history-undo--action-log) | Pass |
| `test_undo_appends_reverted_does_not_rewrite` | Marking reverted keeps the original record id and fields | [Feature list §12](../feature-list.md#12-session-history-undo--action-log) | Pass |
| `test_classify_and_expected_helpers` | Create is undoable; table create is not; delete expects absence | [Feature list §12](../feature-list.md#12-session-history-undo--action-log) | Pass |
| `test_reverse_plan_preserves_empty_expression_and_omits_missing_format` | Reverse plans keep an empty expression and do not invent a formatString | [Feature list §12](../feature-list.md#12-session-history-undo--action-log) | Pass |
| `test_reverse_plan_fails_closed_when_expression_is_none` | A null expression in before-state yields no Create reverse (fail closed) | [Feature list §12](../feature-list.md#12-session-history-undo--action-log) | Pass |
| `test_refused_undo_does_not_write_an_undo_snapshot` | A newer-first refusal leaves the snapshot store unchanged | [Feature list §12](../feature-list.md#12-session-history-undo--action-log) | Pass |
| `test_pending_blocker_has_clear_reason` | A stuck `pending` overlapping change blocks with an explicit pending reason | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), B-09 | Pass |
| `test_session_undo_error_payload_does_not_mark_reverted` | A non-raising MCP error payload fails undo and leaves status `applied` | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), B-10 | Pass |
| `test_session_undo_mark_failure_after_reverse_is_diverged` | Reverse success + mark failure refuses, pairs audit, and records `diverged` | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), B-10 | Pass |
| `test_undo_at_cap_keeps_target_reverted` | Undo at the 50-cap leaves the target `reverted` and does not starve older undoable history | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), B-11 | Pass |

### The session: `tests/test_session.py`

The window's whole conversation with the core, over Anthropic's wire format: a scripted fake Claude, the invented-shape Power BI fake, `RigGovernance` and the product's own agent wiring. No window. The full propose → approve → write → undo exit under Microsoft's policy is in [Microsoft's request shape](#microsofts-request-shape-teststest_real_mcppy).

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_a_scripted_session_runs_end_to_end_up_to_the_write` | A message streams events into a numbered outbox with no gaps; the change waits for approval with its fingerprint and nothing is written; the window can't talk over the card; one approval writes exactly once; the audit pairs; one endpoint, no retries | [Delivery plan, phase 2](../plan/delivery-plan.md#2-native-desktop-app-phases) | Pass |
| `test_the_window_can_answer_only_the_change_that_waits_as_the_card_showed_it` | An answer for another card, or with a different fingerprint than the card showed, is refused and writes nothing; the real answer still works; a second answer to the same card is refused | [Decision log row 36](../decisions.md) | Pass |
| `test_a_decline_writes_nothing_and_the_model_hears_why` | A decline writes nothing, and your reason reaches the model in the next request | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_a_refused_request_is_reported_and_the_conversation_stays_usable` | An empty message is turned away with its reason, recorded for the report, and the next message still runs | [Decision log row 38](../decisions.md) | Pass |
| `test_the_outbox_gives_the_same_events_again_for_the_same_cursor` | Reading the outbox removes nothing: a lost answer loses nothing, and a cursor past the end gives nothing without waiting | [Decision log row 38](../decisions.md) | Pass |

### Connection holder (T-25): `tests/test_connection.py`

Reconnect policy (decision log row 54): before every snapshot, undo, and impact read. Contoso fake only; live Desktop proof is Windows.

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_default_policy_covers_snapshot_undo_impact_only` | Policy reasons are exactly snapshot, undo, impact — not AI turn / approval card / Desktop signal | [Decision log row 54](../decisions.md), [B-04](../../WORKBOARD.md#3-bugs-and-fixes) | Pass |
| `test_connection_string_for_hint_picks_matching_window` | Instance picker matches window title hint or an explicit port | [Decision log row 28](../decisions.md) | Pass |
| `test_ensure_fresh_skips_reasons_outside_the_policy` | `ensure_fresh("ai_turn")` does not Disconnect | [Decision log row 54](../decisions.md) | Pass |
| `test_ensure_fresh_reconnects_for_snapshot_and_sees_desktop_edit` | After a Desktop-file edit, same connection is stale; `ensure_fresh("snapshot")` reconnects and sees the new measure | [B-04](../../WORKBOARD.md#3-bugs-and-fixes), [Tool surface §6](../architecture/mcp-tool-surface.md#6-what-the-editors-reads-showed-t-04-step-3-2026-11-28-on-windows) | Pass |
| `test_ensure_fresh_impact_and_undo_reasons_reconnect` | `undo` and `impact` reasons reconnect | [Decision log row 54](../decisions.md) | Pass |
| `test_checkpoint_snapshot_path_calls_ensure_fresh` | GovernedToolset calls `ensure_fresh("snapshot")` before a pre-change snapshot | [Decision log row 54](../decisions.md), [Brief §9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability) | Pass |
| `test_session_undo_path_calls_ensure_fresh` | `Session.undo` calls `ensure_fresh("undo")` before drift reads | [Decision log row 54](../decisions.md), [Feature list §12](../feature-list.md#12-session-history-undo--action-log) | Pass |
| `test_connection_names_helper` | ListConnections replies yield connection names | [Decision log row 28](../decisions.md) | Pass |
| `test_bind_args_rewrites_stale_connection_name` | After reconnect, `bind_args` replaces a stale `connectionName` with the new pin | [Decision log row 28](../decisions.md), [row 54](../decisions.md) | Pass |
| `test_reconnect_fails_closed_when_connect_cannot_pin` | Failed Connect after Disconnect raises `ReconnectFailed` (no false success) | [Decision log row 54](../decisions.md) | Pass |
| `test_ensure_fresh_propagates_reconnect_failure` | `ensure_fresh` surfaces `ReconnectFailed` | [Decision log row 54](../decisions.md) | Pass |
| `test_session_undo_refuses_when_reconnect_fails` | Undo refuses when reconnect drops the pin | [Decision log row 54](../decisions.md) | Pass |
| `test_checkpoint_rebinds_connection_name_after_reconnect` | Snapshot/write after reconnect use the new pin, not the approved-but-stale name | [Decision log row 28](../decisions.md), [row 54](../decisions.md) | Pass |
| `test_checkpoint_prechange_get_uses_fresh_connection_name` | Update path: post-reconnect pre-change Get names the new pin (empty-Get fail-close) | [Decision log row 28](../decisions.md), [row 54](../decisions.md) | Pass |
| `test_session_connects_on_start_when_holder_has_no_pin` | When the holder has no pin (real-MCP product path), Session Connects after the MCP child starts | [Decision log row 28](../decisions.md) | Pass |
| `test_session_skips_connect_on_start_when_already_pinned` | Pre-pinned Contoso fake does not Connect again at Session start | [Decision log row 28](../decisions.md), [row 48](../decisions.md) | Pass |
| `test_session_connect_miss_keeps_mcp_alive_and_retries_on_send` | Connect miss leaves MCP up (no start error, no RUN_ERROR); send refuses, then succeeds after the model becomes findable | [Decision log row 28](../decisions.md), Bugbot on T-33 | Pass |
| `test_session_send_refuses_when_connect_raises` | Connect exceptions become a plain send refusal (composer stays usable) | [Decision log row 28](../decisions.md), Bugbot on T-33 | Pass |

### Microsoft's request shape: `tests/test_real_mcp.py`

T-29: the Contoso fake that speaks Microsoft's real `request` / reply shape, under `PowerBIGovernance` (not the invented-shape rig policy). Offline only.

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_session_over_real_wire_format_under_power_bi_policy_up_to_the_write` | A scripted session under Microsoft's policy: the write waits with its fingerprint; one approval lands exactly one Create on the real-shape fake; audit pairs; one endpoint | [Delivery plan, phase 2](../plan/delivery-plan.md#2-native-desktop-app-phases), [tool surface §3](../architecture/mcp-tool-surface.md#3-operation-classes-draft) | Pass |
| `test_scripted_session_propose_approve_write_undo` | Phase 2 exit: propose → approve → write → undo; durable snapshot; audit pairs on disk; history event; already-reverted refuses | [Delivery plan, phase 2](../plan/delivery-plan.md#2-native-desktop-app-phases), [Feature list §12](../feature-list.md#12-session-history-undo--action-log) | Pass |
| `test_unclassified_operation_is_refused_before_the_real_shape_server` | An unclassified operation never reaches the real-shape fake; the model is told why; the conversation stays usable | [Decision log row 26](../decisions.md) | Pass |
| `test_a_metadata_read_on_the_real_shape_runs_without_approval` | A List on the real-shape fake runs without an approval card (positive control for the write and refuse cases) | [Tool surface §3](../architecture/mcp-tool-surface.md#3-operation-classes-draft) | Pass |
| `test_agent_write_under_power_bi_policy_pauses_then_runs_once` | Direct agent path: a Create under Power BI policy pauses, then runs once after ledger approval | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_agent_unclassified_under_power_bi_policy_never_reaches_the_server` | Direct agent path: unclassified is refused with the policy reason and leaves no server log line | [Decision log row 26](../decisions.md) | Pass |

### Approvals through AG-UI: `tests/test_ag_ui_approvals.py`

The window talks to the core in AG-UI events (T-04), so these prove the approval guarantees hold on that path. An approval is an AG-UI interrupt, and the answer comes back as a resume entry.

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_ag_ui_write_ends_the_run_with_an_approval_interrupt` | A proposed write ends the run with an interrupt carrying our argument fingerprint; the text streamed first; nothing was written | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_ag_ui_approved_resume_runs_the_write_exactly_once` | After the app records your approval, the resumed run writes once | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_ag_ui_replayed_approval_never_writes_twice` | Sending the same approval again (a double click, a retry) writes nothing more | [Brief §9](../enterprise/enterprise-readiness-brief.md#9-change-management-and-recoverability) | Pass |
| `test_ag_ui_declined_approval_never_writes` | A decline writes nothing, and the model is told your reason | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_ag_ui_approval_the_app_never_recorded_is_refused` | An "approved" answer without the app recording your approval is refused by our ledger ([ADR-0005](../adr/0005-model-layer-pydantic-ai.md) rule 3) | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_ag_ui_approve_with_edits_runs_only_the_edit_you_approved` | Your edited change runs; an edit in the answer that you never approved is refused | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_ag_ui_approval_for_a_call_the_model_never_made_is_rejected` | An approval for a call the model never made is rejected with an error, and nothing runs | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |

## Catalog: app shell (T-31)

### Pusher: `shell/tests/test_pusher.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_pusher_delivers_numbered_batches_in_order` | Numbered outbox events reach the page through `run_js` in order, batched | [ADR-0006](../adr/0006-window-shell-and-chat-page.md) row 38 | Pass |
| `test_pusher_stops_cleanly_when_run_js_fails` | A closed window stops the pusher with an error recorded, not a hang | [ADR-0006](../adr/0006-window-shell-and-chat-page.md) | Pass |

### Demo Session: `shell/tests/test_demo.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_shell_demo_session_numbers_events_and_pauses_on_a_change` | Offline demo Session streams numbered events, pauses on a write, refuses a second message and a second answer to the same card, then writes once on approve | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_shell_demo_propose_approve_write_undo_through_expose` | Propose → approve → write → `undo` via the chat expose list; durable snapshot marked reverted; second undo refused | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), Desktop confirmation prep | Pass |

### Navigation allowlist and page CSP: `shell/tests/test_navigation.py`, `shell/tests/test_chat_page_policy.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_is_allowed_page_url_accepts_only_file_urls_under_dist` | Only `file://` URLs under `interface/dist` are allowed; `https://` and outsiders are refused | [ADR-0006](../adr/0006-window-shell-and-chat-page.md) | Pass |
| `test_is_allowed_page_url_rejects_empty_and_non_file` | Empty and non-file strings are refused | [ADR-0006](../adr/0006-window-shell-and-chat-page.md) | Pass |
| `test_install_navigation_guard_injects_on_loaded` | The shell injects a click/`window.open` guard when the page loads | [ADR-0006](../adr/0006-window-shell-and-chat-page.md) | Pass |
| `test_product_pages_declare_strict_csp` | Chat, editor, and workbench `index.html` and `strict.html` all declare ADR-0006 CSP with `connect-src 'none'` | [ADR-0006](../adr/0006-window-shell-and-chat-page.md) | Pass |
| `test_shell_defaults_to_strict_csp_page` | Shell defaults `--page` to `strict` (chat, editor, workbench) | [ADR-0006](../adr/0006-window-shell-and-chat-page.md) | Pass |
| `test_workbench_names_rune_and_stages` | Rune band + takeover; workflow stage order; Settings dialog; tokens | [T-34](../../WORKBOARD.md), decision log rows 57–59 | Pass |
| `test_workbench_launch_entry_scaffold` | Launch splash (≥5s), Rune greeting, tutorial stub, demo open projects / live empty seed, discovery hooks, session handoff | [T-35](../../WORKBOARD.md), [T-42](../../WORKBOARD.md), decision log rows 60 and 91 | Pass |
| `test_model_health_chip_and_offline_export_align` | Health “Generate maintenance plan” chip is Health-stage + Model tab only; offline Export Report Markdown/JSON match the selected report type | [T-40](../../WORKBOARD.md), Bugbot on PR #29 | Pass |
| `test_custom_chat_rune_usage_keeps_approval_lock` | `RUNE_USAGE` handler does not clear `waitingCard`/`busy` (approval interrupt stays locked) | Rune Efficiency Phase 1 / Bugbot | Pass |
| `test_markdown_source_forbids_anchor_tags_and_href` | Product markdown path forbids `<a>` / `href` in source | Prompt-injected link navigation | Pass |
| `test_marked_link_renderer_emits_no_anchor` | Marked with the product link rule emits no `<a href>` for https/http markdown links (offline Node check) | Prompt-injected link navigation | Pass |

### App shell page bridge: `shell/tests/test_page_bridge.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_shell_page_bridge_with_an_object_lets_a_crafted_call_reach_the_ledger` | Positive control (R-16): a `js_api` object holding the app lets a crafted call approve with no click | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_shell_chat_page_address_has_no_query_or_fragment` | Product chat `file://` addresses have no `?` or `#`; settings go through the bridge (B-03) | [ADR-0006](../adr/0006-window-shell-and-chat-page.md) | Pass |
| `test_shell_page_bridge_with_exposed_functions_reaches_nothing_else` | Chat expose is exactly ready/ping/send/respond/undo/history_load/history_save/mark/finish plus efficiency helpers; crafted paths reach nothing; `ping` still answers | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_shell_undo_expose_refuses_unknown_change` | After Session start, exposed `undo` refuses an unknown `change_id` with a plain reason (no app object) | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), row 36 | Pass |
| `test_shell_build_session_wires_durable_data_root` | `build_session` passes `--data-root` / `--file-key` into Session and wires `mcp` for undo | Desktop confirmation prep, row 51 | Pass |
| `test_shell_history_load_save_round_trip` | Exposed `history_load` / `history_save` persist Change Log JSON under `{data_root}/history/{file_key}/` | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), row 79 | Pass |
| `test_shell_canvas_load_save_round_trip` | Exposed `canvas_load` / `canvas_save` persist design + versions under `{data_root}/canvas/{file_key}/`; image gen gated | Canvas Phase 1 spec §6 / §10 | Pass |
| `test_history_ledger_stale_load_and_persist_key_races` | Stale `loadHistoryForFile` cannot overwrite after a file switch; debounced persist flushes to the prior `file_key` | [Feature list §12](../feature-list.md#12-session-history-undo--action-log), row 79 | Pass |

### Canvas design-spec Node checks: `shell/tests/test_canvas_design_spec.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_canvas_design_spec_and_prompt_determinism` | TS validation, locks, fingerprint stale detection, and prompt/blueprint determinism | Canvas Phase 1 spec §5–§9 | Pass |

### Workbench honesty gates: `shell/tests/test_honesty_gates.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_honesty_gates_permissions_and_history_keys` | Read only ↔ Auto approve mutual exclusion; demo write gate; Code History object keys follow the open calc | Workbench structure review §5 #1–#2 | Pass |

### Workbench band chrome (B-14): `shell/tests/test_band_chrome_density.py`, `shell/tests/test_header_chrome_overlap.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_band_chrome_density_helpers` | Density fit / overlap / next-step helpers escalate before the pill can jam stage nav | [B-14](../../WORKBOARD.md#3-bugs-and-fixes), row 92 | Pass |
| `test_header_chrome_children_do_not_overlap` | Playwright: pill and stage nav bounding boxes do not overlap (gap ≥16) at 900–1300, DPR 1/1.25/1.5, long/short names, light/dark | [B-14](../../WORKBOARD.md#3-bugs-and-fixes) | Pass |
| `test_header_chrome_markup_keeps_custom_caret` | Dist HTML/CSS keep in-pill caret shell, container queries, density classes; `.dock-head` is not `overflow-x: auto` | [B-14](../../WORKBOARD.md#3-bugs-and-fixes), Bugbot on #33 | Pass |

### Editor page addresses and bridge: `shell/tests/test_page_bridge.py` (editor)

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_shell_editor_page_address_has_no_query_or_fragment` | Product editor addresses have no `?` or `#` (B-03) | [ADR-0006](../adr/0006-window-shell-and-chat-page.md) | Pass |
| `test_shell_editor_page_functions_reach_nothing_else` | Editor expose surface is exactly ready/ping/mark/refresh/finish; crafted calls reach nothing | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |

### Power BI backend switch (T-33 / T-42): `shell/tests/test_pbi_backend.py`

Wiring only — never starts Microsoft's binary (row 22). Contoso fake for `--demo` / `--pbi fake`; `--profile` defaults to live Desktop.

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_shell_parse_args_defaults_to_fake_pbi` | `--demo` forces `--pbi fake` with Contoso file hint | Desktop confirmation prep | Pass |
| `test_shell_parse_args_profile_defaults_to_real_pbi` | `--profile` implies `--pbi real`; `--pbi fake` opts out | [T-42](../../WORKBOARD.md), decision log row 91 | Pass |
| `test_shell_parse_args_accepts_real_pbi_and_file` | `--pbi real`, `--file`, `--port`, `--mcp-node-modules` parse | Desktop confirmation prep | Pass |
| `test_file_key_for_slugs_desktop_hint_on_real_default` | Real path slugs `--file` into `file_key` when left at `default` | [Decision log row 51](../decisions.md) | Pass |
| `test_contoso_fake_backend_pre_pins_and_uses_real_shape_toolset` | Fake backend pre-pins and points stdio at `fake_real_mcp.py` | [Decision log row 48](../decisions.md) | Pass |
| `test_microsoft_server_backend_refuses_without_license` | Real backend refuses without a person-accepted license variable | [Decision log row 23](../decisions.md) | Pass |
| `test_microsoft_server_backend_wires_pinned_binary_and_unpinned_holder` | Real backend targets the pinned binary with `--start`, scrubbed env, holder unpinned until Session Connect | [Decision log rows 22, 28, 29](../decisions.md) | Pass |
| `test_build_pbi_backend_switches_on_source` | `build_pbi_backend` selects fake vs real | Desktop confirmation prep | Pass |
| `test_resolve_node_modules_prefers_flag_then_env` | Node-modules path: CLI flag, then `PBI_MCP_NODE_MODULES`, then cwd default | [Brief §12](../enterprise/enterprise-readiness-brief.md#12-software-supply-chain-and-distribution) | Pass |

### Live Desktop discovery (T-42): `shell/tests/test_discovery.py`

Offline fakes/mocks only — never starts Microsoft's binary (row 22). Windows Desktop verification is the owner's.

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_projects_from_instances_maps_desktop_titles` | ListLocalInstances rows → open-project ids/names | [T-42](../../WORKBOARD.md), row 91 | Pass |
| `test_display_name_strips_desktop_suffix` | Window title suffix stripped for UI label | [T-42](../../WORKBOARD.md) | Pass |
| `test_demo_discovery_result_is_contoso_only` | Demo discovery returns Contoso stand-ins | [T-42](../../WORKBOARD.md) | Pass |
| `test_discover_open_projects_empty_and_error` | Empty list → honest empty message; call failure → error | [T-42](../../WORKBOARD.md) | Pass |
| `test_parse_args_profile_implies_real_pbi` | Profile ⇒ real; fake opt-out; demo ⇒ fake | Decision log row 91 | Pass |
| `test_require_real_pbi_ready_messages_when_eula_missing` | Clear refuse when EULA env unset | Decision log row 23 / 91 | Pass |
| `test_workbench_page_config_live_starts_without_contoso` | Live config seeds no Contoso openProjects | [T-42](../../WORKBOARD.md) | Pass |
| `test_pbi_mode_for_profile_fake` | `--pbi fake` with profile is fake mode | [T-42](../../WORKBOARD.md) | Pass |
| `test_catalog_shapes_model_and_calcs` | Catalog → Model tables + Code calc formulas | [T-42](../../WORKBOARD.md) | Pass |
| `test_list_open_projects_via_contoso_fake_session` | Fake MCP discovery + inventory without Microsoft binary | Row 22 | Pass |
| `test_list_open_projects_empty_when_fake_has_no_instances` | `FAKE_REAL_MCP_NO_INSTANCES` → honest empty | [T-42](../../WORKBOARD.md) | Pass |
| `test_workbench_exposes_discovery_hooks` | Expose surface includes list/connect/inventory | [T-42](../../WORKBOARD.md) | Pass |

### App shell metadata reads: `shell/tests/test_metadata.py`

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_shell_app_reads_use_only_metadata_reads_on_the_pinned_connection` | Editor reads are metadata-only on the pinned connection | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_shell_columns_and_measures_keep_their_table` | Columns and measures keep their table for both reply shapes (B-05) | [T-04 test 2](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |
| `test_shell_refresh_sees_a_desktop_edit_only_after_reconnecting` | Desktop edits appear after reconnect, not on the same connection (B-04) | [T-04 test 2](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |
| `test_shell_app_reads_refuse_anything_but_a_metadata_read` | Non-metadata reads are refused before the server | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_shell_catalog_keeps_names_only` | Catalog sent to the page holds names, not expressions | [ADR-0006](../adr/0006-window-shell-and-chat-page.md) | Pass |
| `test_shell_catalog_flags_a_list_that_came_back_full` | A full-page list is flagged | [T-04 test 2](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |
| `test_shell_reply_outlines_keep_shape_not_values` | Reply outlines hide values | [T-04 test 2](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |
| `test_shell_items_are_found_in_any_reply_shape` | Named items are found in any reply shape | [T-04 test 2](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |
| `test_shell_editor_refresh_reads_twice_and_pushes_what_the_new_connection_sees` | Refresh reads twice and pushes the fresh names | [T-04 test 2](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |

## Catalog: window-shell spike

### The chat core behind the step 2 window: `tests/test_chat_core.py`

The page can only send a message and answer the approval card. These show the core keeps the approval guarantees at that boundary, and that events reach the page whole and in order.

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_chat_core_numbers_events_in_order_and_pauses_on_the_change` | Events are numbered from 1 with no gaps; the reply streams in pieces; a proposed change pauses the run with its fingerprint, and nothing is written | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_chat_core_approval_writes_once_and_a_second_answer_is_refused` | An approval writes once; a second answer to the same card (a double click, a replayed call) is refused | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_chat_core_refuses_approval_of_a_change_the_card_did_not_show` | An approval carrying a different fingerprint from the waiting change is refused, and the card can still be answered properly | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_chat_core_decline_writes_nothing_and_the_model_hears_why` | A decline writes nothing, the model is told your reason, and the conversation carries on | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_chat_core_refuses_a_new_message_while_a_change_waits` | A new message waits until the pending change is answered | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_markdown_stand_in_carries_a_code_block_a_list_and_the_hostile_line` | Step 4's stand-in writes a heading, a list, a DAX code block and a hostile line, so the markdown and hostile-line checks always have something to check (PH-19); step 2's plain stand-in is unchanged | [T-04 step 4](../../spikes/window-shell/README.md#what-step-4-checks-and-how) | Pass |
| `test_outbox_waits_for_new_events_and_gives_the_same_ones_again` | The outbox waits for new events, wakes when one arrives, and gives the same events again if asked: a lost answer loses nothing | [T-04 test 1](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |
| `test_stand_in_model_streams_at_the_set_pace` | The stand-in model holds its set pace, so the window measurements stream at a known rate | [T-04 test 1](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |

### What the page can reach through the bridge: `tests/test_page_bridge.py`

These run pywebview's real call dispatcher against a stand-in window. It walks attributes from the `js_api` object with no check on the path (`js_bridge_call` in pywebview's `webview/util.py`, version 6.2.1 as installed, read 2026-11-28).

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_page_bridge_with_an_object_lets_a_crafted_call_reach_the_ledger` | Positive control ([R-16](../../WORKBOARD.md#5-working-rules)): with the usual `js_api` object holding the app, a crafted page call approves a change with no click, even through an underscore name | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_page_address_has_no_query_or_fragment` | The page address has no `?` or `#`, and the page's settings go through the bridge instead. pywebview passes the address through .NET's `Uri`, which reads both as part of the file name (B-03). Linux can't reproduce that, so this pins the rule | [T-04 test 1](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |
| `test_chat_page_addresses_have_no_query_or_fragment` | Step 4's four chat pages have no `?` or `#` in their addresses either, and their settings go through the bridge (B-03) | [T-04 step 4](../../spikes/window-shell/README.md#what-step-4-checks-and-how) | Pass |
| `test_editor_page_address_has_no_query_or_fragment` | The step 3 page's address has no `?` or `#` either, and its settings go through the bridge (B-03) | [T-04 test 2](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |
| `test_editor_page_functions_reach_nothing_else` | The step 3 page has five exposed functions; crafted calls reach nothing else, and an exposed function still answers | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_page_bridge_with_exposed_functions_reaches_nothing_else` | With our exposed functions and no `js_api` object, the same crafted calls reach nothing. Exposed functions still answer | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |

### The editor's model reads: `tests/test_metadata.py`

Step 3's editor gets the model's names from the app's own reads, not the AI's. These run them against [`core/rig/fake_real_mcp.py`](../../core/rig/fake_real_mcp.py) (promoted in T-29), a stand-in in Microsoft's request and reply shape, whose log shows what reached the server.

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_app_reads_use_only_metadata_reads_on_the_pinned_connection` | The app finds and connects to the Desktop model, pins that connection, and every later read names it; only list operations reach the server | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_app_reads_refuse_anything_but_a_metadata_read` | A write or a query asked through the app's reader is refused before the server sees it; a read still runs (the positive control) | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |
| `test_columns_and_measures_keep_their_table` | Columns and measures keep their table, both when the reply doesn't name it (as Microsoft's doesn't) and when it nests them under their table. The tables' own column counts agree (B-05) | [T-04 test 2](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |
| `test_refresh_sees_a_desktop_edit_only_after_reconnecting` | A measure added "in Desktop" stays invisible on the same connection and appears after a reconnect. The stand-in copies what step 3's first Windows run suggested (B-04), which the rerun confirms or not | [T-04 test 2](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |
| `test_editor_refresh_reads_twice_and_pushes_what_the_new_connection_sees` | The editor's Refresh from model, without a window: it reads on the same connection, reconnects, reads again, records both counts and sends the page the fresh names | [T-04 test 2](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |
| `test_reply_outlines_keep_shape_not_values` | The report's outline of a reply keeps field names and list lengths, never values, and hides keys that aren't field names | [Brief §4](../enterprise/enterprise-readiness-brief.md#4-data-inventory-classification-and-egress) | Pass |
| `test_catalog_keeps_names_only` | The server sends expressions, but the page gets names, tables and data types only | [Brief §4](../enterprise/enterprise-readiness-brief.md#4-data-inventory-classification-and-egress) | Pass |
| `test_catalog_flags_a_list_that_came_back_full` | A list that comes back exactly full is flagged, since Microsoft's server cuts lists off at a limit; one that fits isn't | [T-04 test 2](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |
| `test_items_are_found_in_any_reply_shape` | Named items are found in a reply's data, in a plain list or nested deeper; anything else gives nothing | [T-04 test 2](../../spikes/window-shell/README.md#the-four-passfail-tests) | Pass |

### Step 4's page-policy and hostile-line checks: `tests/test_measure_step4.py`

Step 4's first Windows run passed its strict-page check with 555 blocked reports where our controls make one, because the check compared kinds of report, not counts (B-07). These tests are that check's positive control.

| Test | What it proves | Requirement | Result |
|---|---|---|---|
| `test_strict_check_counts_blocked_reports_not_just_kinds` | Positive control ([R-16](../../WORKBOARD.md#5-working-rules)): one report more than expected fails, even of a kind we expect, and so do the first run's 555, a control that didn't report, a new kind, any report on the normal page, and a run with no numbers. Exactly the expected reports pass | [T-04 step 4](../../spikes/window-shell/README.md#what-step-4-checks-and-how) | Pass |
| `test_expected_reports_name_only_our_controls_and_zods_check` | Each page's allowance is our two controls. Only assistant-ui's has one more, a blocked `eval`, and the code names its source (zod's `allowsEval`) | [T-04 step 4](../../spikes/window-shell/README.md#what-step-4-checks-and-how) | Pass |
| `test_hostile_line_must_arrive_and_show_as_text` | A page that dropped the hostile line, or drew it as HTML, fails: it must show as text once per reply (decision log row 42) | [Brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates) | Pass |

## Catalog: config contract checks

[`tools/validate_config.py`](../../tools/validate_config.py) runs three groups of checks. Run it to see each one by name.

| Group | Checks | What they prove |
|---|---|---|
| Examples | 6 | Every example endpoint profile and policy is valid |
| Other hosts and edge cases | 5 | Hosts without an example file, and valid edge cases (a gateway key in a custom header, a developer key from an environment variable) |
| Bad configurations | 19 | Rejected: fallback blocks, endpoint lists, model substitution, plaintext keys, enterprise keys from environment variables, credential headers, proxy URLs with passwords, plain-http gateways, wrong auth for a host, `inference_geo` where unsupported, wildcard hosts, and policy contradictions |

## Run log

| Date | Suite | Where | Versions | Result | Notes |
|---|---|---|---|---|---|
| 2026-11-30 | Product path Desktop confirmation | Windows machine, throwaway Desktop model **Throwaway** | `@microsoft/powerbi-modeling-mcp` 1.0.1; product `shell/` + `interface/dist`; live Claude via `env:` profile; `main` at `a2061b5` (after #11/#12) | Passed minimum slice | Product window + live Claude + `--pbi real`; Approve Update Fact[Test Value 2] (5→7); `Session.undo` restored to 5; drift refuse when Desktop set to 6. Contoso/Throwaway only; no secrets. [Session note](../brainstorm/sessions/2026-11-30-windows-desktop-confirmation.md) |
| 2026-11-26 | Config contract | Cloud session (Linux) | jsonschema 4.26.0 | 30 of 30 | First run |
| 2026-11-27 | Pydantic AI limits, offline | Cloud session (Linux) | pydantic-ai-slim 2.76.0, anthropic 2.14.0, mcp 2.3.0, Python 3.13.18 | 46 of 46 | Three full runs, plus one from a fresh install of the pinned requirements |
| 2026-11-27 | Pydantic AI limits, live | Cloud session (Linux) to `api.anthropic.com` | Same; model `claude-opus-5-5` | 1 passed, 2 not run | The other two need `ANTHROPIC_API_KEY`, which has to be an environment variable ([PH-10](../../WORKBOARD.md#4-potholes)) |
| 2026-11-27 | Pydantic AI limits, offline | Windows machine | Same packages; Python 3.13.17 | 45 of 46 | The one failure was the test's own network watcher, blind on Windows (B-02). Fixed the same day |
| 2026-11-27 | Pydantic AI limits, offline | Windows machine | Same packages; Python 3.13.17 | 46 of 46 | After the B-02 fix |
| 2026-11-27 | Pydantic AI limits, live | Windows machine to `api.anthropic.com` | Same; model `claude-opus-5-5` | 1 passed, 2 blocked | The wrong-key test passed. The API refused the other two: "Your credit balance is too low". That refusal became three offline cases |
| 2026-11-27 | Pydantic AI limits, offline | Cloud session (Linux) | Same; Python 3.13.18 | 49 of 49 | With the three new quota cases |
| 2026-11-28 | Pydantic AI limits, live | Windows machine to `api.anthropic.com` | Same; model `claude-opus-5-5`; Python 3.13.17 | 3 of 3 | After API credit was added to the test account |
| 2026-11-28 | Pydantic AI limits, offline | Cloud session (Linux) | Same, plus ag-ui-protocol 1.0.0; Python 3.13.18 | 60 of 60 | With the 7 AG-UI approval cases; 3 live tests skipped |
| 2026-11-28 | Window shell, offline | Cloud session (Linux) | pywebview 6.2.1 (its dispatcher only, no window), same Pydantic AI packages | 9 of 9 | The step 2 core and the page bridge. The step 2 page, core and driver also ran in headless Chromium with a stand-in bridge: push, pull and the strict page all passed |
| 2026-11-28 | Window shell, offline | Cloud session (Linux) | Same | 22 of 22 | After the B-04 and B-05 fixes. The headless check now runs the column context on replies without table names, and passes |
| 2026-11-29 | Chat library footprint gate | Cloud session (Linux) | Node 22, headless Chromium 158; exact versions in `gate/*/package.json` | Ran | The evidence for decision log row 41, rerun from committed files |
| 2026-11-29 | Window shell, headless browser checks | Cloud session (Linux) | Playwright 1.63.0, Chromium 158 | 9 of 9 | Steps 2, 3 and 4, normal and strict pages, each judged by its measuring script |
| 2026-11-29 | Window shell, offline | Cloud session (Linux) | Same, plus the step 4 pages: assistant-ui 0.15.36, react-ag-ui 0.1.10, marked 18.2.0, DOMPurify 3.4.18, React 19.3.1 | 24 of 24 | Both step 4 pages passed every check in headless Chromium, normal and strict. CopilotKit 1.88.0 set aside on footprint before the build |
| 2026-11-29 | Core, offline | Cloud session (Linux) | Same Pydantic AI packages, Python 3.13 | 77 of 77 | T-12: the limit suite moved into `core/` and grew by 17 tests: prompt caching, how the server is started, and the session over the real wire format. 3 live tests skipped |
| 2026-11-29 | Core, offline | Cloud session (Linux) | Same; Python 3.12 | 101 of 101 | T-28: profile load, Credential Manager / env secret resolution, preflight capability card, and real mode instructions. 3 live tests skipped |
| 2026-11-29 | Core, offline | Cloud session (Linux) | Same; Python 3.12 | 106 of 106 | T-29: Contoso fake in Microsoft's request shape under PowerBIGovernance; session and agent paths. 3 live tests skipped |
| 2026-11-29 | Core, offline | Cloud session (Linux) | Same; Python 3.12 | 135 of 135 | T-30 Bugbot high (B-08–B-11): per-call before-state, pending/failed lifecycle, undo contract, cap protect. 3 live tests skipped |
| 2026-11-29 | Core, offline | Cloud session (Linux) | Same; Python 3.12 | 136 of 136 | Forward writes also fail-close on non-raising MCP error payloads (same helper as undo). 3 live skipped |
| 2026-11-29 | App shell, offline | Cloud session (Linux) | pywebview 6.2.1 (dispatcher only), same Pydantic AI packages; interface build marked 18.2.0 / DOMPurify 3.4.18 / Monaco 0.57.0 | 18 of 18 | T-31: Pusher, expose surface, page addresses, demo Session, editor metadata. No WebView2 claim |
| 2026-11-29 | App shell, offline | Cloud session (Linux) | Same; Node marked 18.2.0 for the markdown safety script | 28 of 28 | After WebView navigation hardening: CSP on all product pages, non-navigating markdown links, file:// allowlist + load-time click guard |
| 2026-11-29 | App shell, offline | Cloud session (Linux) | Same Pydantic AI packages; pywebview 6.2.1 dispatcher only | 31 of 31 | Shell expose adds `undo`; durable `--data-root` / `--file-key` / `mcp` wiring; invent-shape fake persists measures for drift. No WebView2 claim |
| 2026-11-29 | Window shell, offline | Cloud session (Linux) | Same window-shell packages | 39 of 39 | Reconfirmed while adding CI (T-05) |
| 2026-11-29 | CI workflow | GitHub Actions | Python 3.13 | Added | T-05: checks.yml runs config/links/catalog, core pytest, window-shell pytest on push and PR |
| 2026-11-29 | Window shell, step 4 | Windows machine | pywebview 6.2.1, WebView2 158; the step 4 pages as built | 5 of 6 runs passed | Every automatic run on both pages, normal and strict, and our page's hands-on run. assistant-ui's hands-on run recorded only a click on Finish. The strict runs' 555 and 2 blocked reports passed a check that didn't count them (B-07) |
| 2026-11-29 | Window shell, offline | Cloud session (Linux) | Same | 39 of 39 | With the 3 B-07 tests |
| 2026-11-29 | Window shell, step 4 (rerun) | Windows machine | Same, with B-07 fixed and raw HTML shown as text | 6 of 6 runs passed | Every check on both pages, the hands-on runs included. Each strict page made exactly the expected blocked reports: our page 1 blocked handler, down from 555 |
| 2026-11-29 | Window shell, headless browser checks | Cloud session (Linux) | Playwright 1.63.0, Chromium 158 | 11 of 11 | After B-07 and row 42: counted reports and the hostile line shown as text; a typed hands-on run per page; the sanitizer probe: one report per parse, nothing ran |
| 2026-11-28 | Window shell, step 3 (automatic rerun) | Windows machine, throwaway model in Desktop | Server 1.0.1 with `--readonly`; WebView2 158 | Passed | Both pages, every context including columns; test 2 passes, so pywebview passes all four tests (decision log row 39) |
| 2026-11-28 | Window shell, step 3 (hands-on rerun) | Windows machine, throwaway model in Desktop | Server 1.0.1 with `--readonly` | Passed | Same connection: 16 measures; after reconnecting: 17, with the measure you added. 44 of 44 columns. Slowest input 96 ms |
| 2026-11-28 | Window shell, step 3 | Windows machine, throwaway model in Desktop | Server 1.0.1 with `--readonly`; WebView2 158 | Ran; 2 problems | Suggestions within 19 ms on your model and 10 ms at 12,000 columns (95th percentile); typing at full frame rate; the strict page proved its policy in force; no listening port. Refresh never saw a Desktop edit (B-04); the column context was never run (B-05) |
| 2026-11-28 | Window shell, offline | Cloud session (Linux) | Same, plus monaco-editor 0.57.0 and esbuild 0.28.2 for the page | 17 of 17 | With step 3's 7 tests. The step 3 page, core and driver also passed every check in headless Chromium with the stand-in server, on the normal and strict pages |
| 2026-11-28 | Window shell, step 2 (rerun) | Windows machine | pywebview 6.2.1, pythonnet 3.2.1, WebView2 158 | Passed | 3 automatic runs and the hands-on run, every check; [results](../../spikes/window-shell/README.md#results). WebView2 made its own outbound HTTPS connections (T-24) |
| 2026-11-28 | Window shell, step 2 | Windows machine | pywebview 6.2.1, pythonnet 3.2.1 | Did not start | Every window showed ERR_FILE_NOT_FOUND: .NET's `Uri` read the page address's `?` as part of the file name (B-03). Fixed the same day |
| 2026-11-28 | Window shell, offline | Cloud session (Linux) | Same | 10 of 10 | After the B-03 fix; push, pull and strict-page runs pass again in headless Chromium |
| 2026-11-28 | Real MCP probe | Windows machine | `@microsoft/powerbi-modeling-mcp` 1.0.1; same Python packages | Ran | 21 tools in each mode; started in 1.2 to 1.5 s; [findings](../architecture/mcp-tool-surface.md) |
| 2026-11-28 | Window shell, step 1 | Windows machine | pywebview 6.2.1, pythonnet 3.2.1, PyInstaller 6.22.3 | Passed | 7 runs; no listening port; the bridge stays responsive while the model layer loads; [results](../../spikes/window-shell/README.md#results) |
| 2026-11-28 | Token count | Windows machine to `api.anthropic.com` (free endpoint) | `claude-opus-5-5` | Ran | 31,835 / 35,278 / 35,549 tokens for 17 / 20 / 21 tools; identical on both routes; the API's tool preamble is about 286 |
| 2026-11-28 | Packaging | Windows machine | PyInstaller 6.22.3, one-folder builds | Passed | Both routes run frozen, including Microsoft's real server over stdio; Defender clean; [results](../../spikes/packaging/README.md#results) |
| 2026-11-28 | Real MCP governed writes | Windows machine, throwaway PBIP in Desktop | Server 1.0.1, MCP protocol 2025-11-25 | Passed | Approved writes land and undo; `--readonly` refuses; a bad batch applies nothing; updates are partial; no server confirmation in any session |
| 2026-11-28 | Real MCP reads and refusals (rerun) | Windows machine, throwaway PBIP in Desktop | Server 1.0.1 with `--readonly` | 22 of 22 | Connection name from ListConnections; the audit log confirmed database, measure, query and model calls |
| 2026-11-28 | Real MCP reads and refusals | Windows machine, throwaway PBIP in Desktop | Server 1.0.1 with `--readonly` | 20 of 21 | All safety checks passed, confirmed by Microsoft's audit log. The miss: GetConnection needs a connection name. [Findings](../architecture/mcp-tool-surface.md#4-what-step-2-showed-2026-11-28-on-windows) |

## Adding a test

1. Write it in the right suite, with a name that says what it proves.
2. Add a row to the catalog above. `tools/check_test_catalog.py` fails until you do.
3. Run it. Update the Result column, and add a run-log row when results change.
