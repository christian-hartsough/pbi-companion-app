"""Product chat/editor pages ship ADR-0006 CSP; markdown never emits navigable links."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

from shell.chat import page_url, parse_args
from shell.editor import page_url as editor_page_url
from shell.editor import parse_args as editor_parse_args
from shell.paths import REPO
from shell.workbench import page_url as workbench_page_url

CHAT_SRC = REPO / "interface" / "chat"
EDITOR_SRC = REPO / "interface" / "editor"
WORKBENCH_SRC = REPO / "interface" / "workbench"
CSP_MARK = 'http-equiv="Content-Security-Policy"'
CONNECT_NONE = "connect-src 'none'"


def _workbench_ts_file(name: str) -> str:
    return (WORKBENCH_SRC / "src" / name).read_text(encoding="utf-8")


def _workbench_ts_corpus() -> str:
    """All workbench TypeScript sources — stage modules after T-41 split."""
    src = WORKBENCH_SRC / "src"
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(src.glob("*.ts")))


@pytest.mark.parametrize("path", [
    CHAT_SRC / "index.html",
    CHAT_SRC / "strict.html",
    EDITOR_SRC / "index.html",
    EDITOR_SRC / "strict.html",
    WORKBENCH_SRC / "index.html",
    WORKBENCH_SRC / "strict.html",
])
def test_product_pages_declare_strict_csp(path: Path):
    html = path.read_text(encoding="utf-8")
    assert CSP_MARK in html
    assert CONNECT_NONE in html
    assert "script-src 'self'" in html


def test_shell_defaults_to_strict_csp_page():
    chat = parse_args([])
    assert chat.page == "strict"
    assert page_url(chat).endswith("/strict.html")
    editor = editor_parse_args([])
    assert editor.page == "strict"
    assert editor_page_url(editor).endswith("/strict.html")
    workbench = parse_args([])
    assert workbench.page == "strict"
    assert workbench_page_url(workbench).endswith("/workbench/strict.html")


def test_workbench_names_rune_and_stages():
    html = (WORKBENCH_SRC / "strict.html").read_text(encoding="utf-8")
    assert "Rune" in html
    assert 'class="rune-chat"' in html  # shared log — not a stage
    assert 'id="new-chat"' in html
    assert 'id="rune-expand"' in html  # dock Expand / Minimize — not a top-band control
    assert "Talk to Rune" not in html or html.count("Talk to Rune") == 1  # composer placeholder only
    assert 'id="rune-takeover"' not in html
    assert 'id="close-takeover"' not in html
    assert "Back to stage" not in html
    assert 'id="rune-expression"' not in html  # no little head icon in the band
    assert 'aria-label="Settings"' in html and "settings-cog" in html
    assert 'id="mode"' not in html
    assert 'id="instructions"' not in html
    assert 'class="dock-head"' in html
    assert "rune-mascot-dock.png" in html
    assert 'class="workbench-body"' in html
    assert 'class="takeover-bar"' not in html
    assert html.index('id="rune-expand"') > html.index('class="dock-head"')
    assert 'id="dock-resize"' in html
    assert 'class="standards-section-nav"' in html
    assert 'id="standards-editor"' in html
    assert 'class="standards-sections"' not in html
    for section in ("general", "model", "code", "history", "canvas", "health"):
        assert f'data-std-section="{section}"' in html
    assert 'data-stage="chat"' not in html
    # Workflow menu order: Standards → Model → Code → History → Canvas → Health
    order = ["standards", "model", "code", "history", "canvas", "health"]
    positions = [html.index(f'data-stage="{s}"') for s in order]
    assert positions == sorted(positions)
    assert 'id="health-model"' in html and "Model Health" in html
    assert 'data-health-tab="model"' in html
    assert 'id="health-efficiency"' in html and "Rune Efficiency" in html
    assert 'data-health-tab="hygiene"' not in html
    assert 'id="session-cost"' in html and 'id="setting-show-usage"' in html
    assert 'id="model-diagram"' in html and 'id="model-layout"' in html
    assert 'id="model-fit"' in html and 'id="model-minimap"' in html
    assert 'id="model-viewport"' in html
    assert 'id="model-explorer-toggle"' in html
    assert 'id="model-table-search"' in html
    assert 'id="model-rel-strip"' in html
    assert 'id="model-rel-propose"' in html and 'id="model-rel-apply"' in html
    assert 'id="fields-fact-sales"' in html and "model-node-fields" in html
    assert 'data-table="fact-sales"' in html
    assert "rune-mascot-full.png" in html
    assert 'id="code-dock-collapse"' in html and 'id="code-dock-restore"' in html
    assert (REPO / "interface" / "shared" / "rune-mascot-full.png").is_file()
    assert 'id="code-draft"' in html and 'id="code-copy"' in html
    assert 'id="code-undo"' in html and 'id="code-redo"' in html
    assert 'id="code-standards"' in html
    assert 'id="code-calc-title"' in html
    assert 'id="code-new-calc"' in html and 'id="code-apply"' in html
    assert 'id="code-result-prev"' in html and 'id="code-result-curr"' in html
    assert 'id="code-result-refresh"' in html
    assert 'id="code-calc-search"' in html and 'id="code-calc-list"' in html
    assert 'id="code-tab-calcs"' in html and 'id="code-tab-compare"' in html
    assert 'id="code-panel-compare"' in html and 'id="code-compare-diff"' in html
    assert 'id="code-kind"' not in html and 'id="copy-m"' not in html
    assert 'role="dialog"' in html  # Settings stays a dialog
    tokens = (REPO / "interface" / "shared" / "tokens.css").read_text(encoding="utf-8")
    assert "--rune-accent:" in tokens
    assert "#33e6ff" in tokens.lower() or "#33E6FF" in tokens
    css = (WORKBENCH_SRC / "workbench.css").read_text(encoding="utf-8")
    assert "z-index: 50" in css  # Rune band in front
    assert "rune-takeover-active" in css
    assert "grid-template-columns: minmax(0, 1fr) minmax(0, auto) minmax(0, 1fr)" in css  # centered stages
    assert "container-type: inline-size" in css  # B-14 band container queries
    assert "band-hide-word" in css and "session-file-caret" in css
    assert ".workbench-body" in css
    assert "--rune-dock-width" in css or "dock-resize" in css
    assert "DOCK_MIN_PCT" not in css
    assert "body.rune-takeover-active .stage-nav" not in css  # tabs stay clickable when expanded
    assert ".standards-section-nav" in css and ".standards-editor" in css
    assert ".stage[hidden]" in css and "display: none !important" in css  # stages must hard-hide
    assert "visibility: hidden" not in css.split(".stage {", 1)[1].split(".stage.is-active", 1)[0]
    assert ".model-table-search" in css and ".model-rel-strip" in css
    assert (REPO / "interface" / "shared" / "rune-mascot-dock.png").is_file()
    assert (REPO / "interface" / "shared" / "rune-mascot-greet.png").is_file()
    ts = _workbench_ts_corpus()
    runtime_ts = _workbench_ts_file("workbench-runtime.ts")
    assert "enterTakeover" in ts and "exitTakeover" in ts and "newChat" in ts
    assert "syncExpandControl" in ts
    assert "wireDockResize" in ts and "DOCK_MIN_PCT = 15" in ts and "DOCK_MAX_PCT = 75" in ts
    assert "selectStandardsSection" in ts and "wireStandardsEditor" in ts
    assert "wireModelStage" in ts and "drawModelEdges" in ts and "selectModelTable" in ts
    assert "selectModelEdge" in ts and "filterModelTables" in ts
    assert "fitModelCamera" in ts and "updateModelMinimap" in ts and "zoomModelAt" in ts
    assert "MODEL_FIELD_VISIBLE" in ts and "proposeFieldRelationship" in ts
    assert "wireModelFieldDrag" in ts and "showRelationshipPropose" in ts
    assert "wireCodeStage" in ts and "openCodeCalc" in ts and "refCodeCalc" in ts
    assert "code-dock-collapse" in ts or "setCodeDockCollapsed" in ts or "code-side-dock" in ts
    assert "filterCodeCalcs" in ts and "DEMO_CALCS_BY_PROJECT" in ts and "activeCodeCalcs" in ts
    assert "syncConnectedFile" in ts and "refreshCodeForConnectedFile" in ts
    assert "selectCodeDockTab" in ts
    assert "scoreCodeStandards" in ts and "undoCodeDraft" in ts and "redoCodeDraft" in ts
    assert "startNewCalc" in ts and "applyCodeCalc" in ts and "calcDisplayName" in ts
    assert "refreshCurrentResult" in ts
    assert "setCodeDraft" in ts and "selectCodeRange" in ts and "highlightCodeText" in ts
    assert "tryDemoFormulaChat" in ts
    assert "isApplyChatIntent" in ts and "tryBindNewCalcChat" in ts
    assert "threadHasMessages" in ts and "refreshModelAfterLayout" in ts
    assert "pendingNewCalcMeta" in ts and "newCalcAwait" in ts
    assert "refreshNewCalcAwait" in ts and "isReservedNewCalcChat" in ts
    assert "reservedNewCalcChatPrompts" in ts
    assert "CHAT_SUGGESTION_PROMPTS" in ts and "CODE_AI_ACTION_PROMPTS" in ts
    assert "Improve this formula" in ts and "Explain this formula" in ts and "Optimize this formula" in ts
    # Every dock suggestion chip must be reserved (Bugbot: AI/suggestion → New Calc name).
    for match in re.finditer(r'data-suggestion="([^"]+)"', html):
      assert match.group(1) in ts
    assert "NEW_CALC_TABLE_TOKEN" in ts and "named|called|name" in ts
    assert "?!on" in ts  # kind+name compound must not treat “on …” as the name
    assert "getCodeDraft," in ts or "getCodeDraft:" in ts or "getCodeDraft" in ts
    assert "minimizeDock" in ts and "restoreDock" in ts and "rune-dock-minimized" in css
    assert "getRunePermissions" in ts and "fullDataAccess" in ts
    assert "FULL_DATA_REQUIRED_MSG" in ts and "renderCurrentResult" in ts
    assert 'id="rune-permissions"' in html and 'id="rune-skills"' in html
    assert 'id="rune-minimize"' in html and 'id="rune-edge"' in html
    assert 'class="dock-icon-btn"' in html
    assert 'aria-label="Permissions"' in html and 'aria-label="Skills"' in html
    assert 'aria-label="Expand chat"' in html
    assert 'class="icon-restore-dock"' in html  # Expand toggles to restore left dock
    assert 'aria-label="Minimize chat to the left edge"' in html
    assert 'id="composer-model"' not in html  # Open Model icon removed from composer
    assert 'id="composer-context"' not in html  # connected file moved to band chrome
    assert 'id="session-file"' in html and 'id="session-connection"' in html
    assert "connectSessionFile" in ts and "applyTheme" in ts
    assert 'name="rune-theme"' in html
    assert "min-height: 168px" in css  # Model details strip vertical room
    # enterTakeover lives in workbench-runtime; refreshModelAfterLayout moved to model-stage.
    enter_takeover = runtime_ts.split("function enterTakeover", 1)[1].split("function exitTakeover", 1)[0]
    assert "applyNav(null)" in enter_takeover  # no stage highlight while takeover owns the view
    # Minimize sits to the left of Expand in the dock icon strip
    assert html.index('id="rune-minimize"') < html.index('id="rune-expand"')
    assert 'id="input" type="text"' in html  # one-line composer
    assert "flex-flow: row nowrap" in css
    assert 'class="dock-mascot"' not in html  # chrome mascot removed; message avatars remain
    assert 'class="msg-avatar"' in html
    assert "Ask away" not in html
    assert 'class="dock-sub"' not in html
    assert "Read only" in html and "Auto approve" in html and "Full data access" in html
    assert ">Permissions<" not in html and ">Skills<" not in html
    assert ">Expand<" not in html and ">Minimize<" not in html
    assert "rune-logo-r-polished.png" in html
    assert 'data-table-expand="' in html and 'class="model-node-select"' in html
    assert "startThinking" in ts and "finishThinking" in ts
    assert "hasLiveChatBridge" in ts and "THINKING_MESSAGES" in ts
    assert "showTableDetailsStrip" in ts
    assert "user-select: none" in css
    # Code mockup structure (ice-cyan scaffold)
    assert 'class="stage-nav-icon"' in html
    assert 'id="chat-suggestions"' in html and 'class="msg-avatar"' in html
    assert 'class="code-rail"' in html
    assert 'class="code-ai-actions"' not in html  # AI actions under formula removed
    assert 'AI actions' not in html and 'Add error handling' not in html
    assert '.code-ai-actions' not in css
    assert 'data-toolbelt="formula"' in html
    assert 'data-formula-tool="enforce-standards"' in html
    assert 'data-formula-tool="comment-code"' in html
    assert 'data-formula-tool="remove-comments"' in html
    assert 'data-formula-tool="optimize"' in html
    assert 'data-formula-tool="debug"' in html
    assert 'data-formula-tool="document"' in html
    assert 'data-formula-tool="compare"' in html
    assert 'data-formula-tool="save-snippet"' in html
    assert "code-rail-divider" in html
    assert 'data-inspector-tab="results"' in html
    assert 'data-inspector-tab="perf"' in html
    assert 'data-inspector-tab="docs"' in html
    assert 'data-inspector-tab="history"' in html
    assert 'data-inspector-tab="deps"' in html
    assert 'data-inspector-tab="standards"' in html
    assert 'data-inspector-tab="tests"' in html
    assert 'id="code-result-copy"' in html
    assert 'id="code-result-delta"' in html
    assert 'id="code-calc-context"' in html
    assert "inspect-perf-compare" in html
    assert "inspect-open-history-stage" in html
    assert "Open History stage" in html
    assert 'id="stage-history"' in html and 'class="stage stage-history"' in html
    assert 'id="history-log-list"' in html and 'id="history-inspector"' in html
    assert 'data-hist-tab="changes"' in html and 'data-hist-tab="impact"' in html
    assert 'data-hist-tab="validation"' in html and 'data-hist-tab="details"' in html
    assert "data-code-hist-tab" not in html
    assert "inspect-history-detail" not in html
    assert "DEMO_HISTORY_CHANGES" in ts and "wireHistoryStage" in ts
    assert "openHistoryStageForChange" in ts
    assert "recordHistoryChange" in ts and "loadHistoryForFile" in ts
    assert "history_load" in ts or "installHistoryPersistBridge" in ts
    assert "undoViaBridge" in ts
    assert 'id="stage-canvas"' in html and 'class="stage stage-canvas"' in html
    assert 'data-canvas-tab="blockout"' in html and 'data-canvas-tab="mockup"' in html
    assert 'data-canvas-tab="blueprint"' in html
    assert 'data-canvas-dock-tab="layout"' in html and 'data-canvas-dock-tab="elements"' in html
    assert 'data-canvas-dock-tab="style"' in html and 'data-canvas-dock-tab="context"' in html
    assert "Concept mockup · illustrative data" in html
    assert 'data-canvas-phases="blockout"' in html  # Undo/Redo layout-only
    assert 'data-canvas-phases="mockup"' in html  # Generate on Mockup
    assert 'data-canvas-phases="blueprint"' in html  # Lock & approve / Export
    assert "wireCanvasStage" in ts and "installCanvasPersistBridge" in ts
    assert "canvas_load" in ts and "image_generation_capabilities" in ts
    canvas_ts = (WORKBENCH_SRC / "src" / "canvas-stage.ts").read_text(encoding="utf-8")
    assert "applyPhaseToolbar" in canvas_ts
    assert ".stage-canvas" in css and ".canvas-blockout-stage" in css
    ledger_ts = (REPO / "interface" / "workbench" / "src" / "history-ledger.ts").read_text(
        encoding="utf-8"
    )
    assert "flushPendingPersist" in ledger_ts and "loadGeneration" in ledger_ts
    assert "pendingPersist" in ledger_ts
    assert "renderInspectorPayload" in ts and "history-ledger" in ts
    assert "MAX_HISTORY_PER_FILE" in (REPO / "interface" / "workbench" / "src" / "history-ledger.ts").read_text(encoding="utf-8")
    assert "DAX Info" not in html
    assert "appendBubble" in ts and "CHAT_ACTION_CARDS" in ts
    assert "renderCalcContext" in ts and "selectInspectorTab" in ts
    assert "renderInspectDocs" in ts and "renderInspectResultMeta" in ts
    assert "runFormulaTool" in ts and "recordToolInvocation" in ts
    assert "getToolInvocationLog" in ts and "stripDaxComments" in ts
    assert "Never invent unverified business context" in ts
    assert "rune:tool-invocation" in ts
    assert "stroke-width: 1.75" in css
    assert "transition-delay: 300ms" in css
    assert "var(--rune-accent" in css
    assert "DAX query and Trace ops stay blocked" not in html
    assert 'id="takeover-hero"' in html and 'id="takeover-starters"' in html
    assert "App tour" in html and "Workshop a calc" in html
    assert "Review data model" in html and "Health Check" in html
    assert "TAKEOVER_STARTERS" in ts and "sendChatMessage" in ts
    assert "chatBridge" in ts and "RUNE_USAGE" in ts
    assert "refreshEfficiencyDashboard" in ts and "rune:tool-invocation" in ts
    assert "record_tool_invocation" in ts
    # Bugbot: settings toggle must re-fetch live session cost (not blank to "Session: —").
    sync_fn = ts.split("function syncEfficiencySettingsFromUi", 1)[1].split("function ingestToolInvocation", 1)[0]
    assert "session_usage_summary" in sync_fn
    assert 'empty_label: "Session: —"' not in sync_fn
    # Bugbot: ledger rows with missing calculated_cost show Unavailable, never $0 by event_kind alone.
    refresh_fn = ts.split("function refreshEfficiencyDashboard", 1)[1].split("function syncEfficiencySettingsFromUi", 1)[0]
    assert "Unavailable" in refresh_fn
    assert '? "$0"' not in refresh_fn
    assert ': "$0"' not in refresh_fn
    # Bugbot: live bridge ends thinking, renders interrupts, attaches footer past thinking bubble.
    bridge_fn = ts.split("function handleWorkbenchBridgeEvent", 1)[1].split("const chatBridgeBatch", 1)[0]
    assert "finishThinking" in bridge_fn
    assert "showLiveApprovalCard" in bridge_fn
    assert 'outcome.type === "interrupt"' in bridge_fn
    assert "latestRealAssistantBubble" in bridge_fn
    assert ".bubble.assistant:last-of-type" not in bridge_fn
    assert "thinking-bubble" in ts.split("function latestRealAssistantBubble", 1)[1].split("function describeToolChange", 1)[0]
    # Bugbot: RUNE_USAGE must not Ready over an open approval; newChat clears approval lock;
    # approve resume does not arm the 18s timeout; respond keeps approvalPending.
    rune_block = bridge_fn.split('ev.type === "RUNE_USAGE"', 1)[1].split('ev.type === "RUN_FINISHED"', 1)[0]
    assert "approvalPending" in rune_block
    answer_fn = ts.split("function answer(approved", 1)[1].split("approve.addEventListener", 1)[0]
    assert "armTimeout: false" in answer_fn
    assert "!reply || reply.ok === false" in answer_fn
    assert "bridge unavailable" in answer_fn
    # Failure path clears the lock; success path keeps approvalPending until TOOL_CALL_RESULT.
    fail_block = answer_fn.split("!reply || reply.ok === false", 1)[1].split(
      "Keep approvalPending until", 1
    )[0]
    assert "approvalPending = false" in fail_block
    success_block = answer_fn.split("Keep approvalPending until", 1)[1]
    assert "approvalPending = false" not in success_block
    new_chat = ts.split("function newChat()", 1)[1].split("function offlineStarterReply", 1)[0]
    assert "resetLiveApprovalState" in new_chat
    assert "function resetLiveApprovalState" in ts
    start_fn = ts.split("function startThinking", 1)[1].split("function appendBubble", 1)[0]
    assert "armTimeout" in start_fn
    assert "if (!armTimeout) return" in start_fn
    assert "opacity: 0.5" in css
    assert "rune-takeover-chatting" in css
    assert "linear-gradient(" in css and ".rune-chat .composer" in css
    assert "border-top: none" in css
    assert '["standards", "model", "code", "history", "canvas", "health"]' in ts
    assert "Hands-on" not in ts or 'mode.textContent' not in ts
    # Expand preserves existing thread; exitTakeover refits Model
    enter_fn = runtime_ts.split("function enterTakeover", 1)[1].split("function exitTakeover", 1)[0]
    assert "threadHasMessages()" in enter_fn
    exit_fn = runtime_ts.split("function exitTakeover", 1)[1].split("export const efficiencyPrefs", 1)[0]
    assert "refreshModelAfterLayout()" in exit_fn
    # Expanded stage click minimizes onto that stage
    switch_fn = runtime_ts.split("function switchStage", 1)[1].split("function hidePropose", 1)[0]
    assert "if (takeover)" in switch_fn and "exitTakeover()" in switch_fn


def test_workbench_launch_entry_scaffold():
    """Launch: delayed splash, Rune greeting, tutorial stub, demo open projects, session handoff."""
    html = (WORKBENCH_SRC / "strict.html").read_text(encoding="utf-8")
    assert 'id="launch-splash"' in html
    assert 'id="launch-welcome"' in html
    assert 'id="launch-tutorial"' in html
    assert 'id="launch-project-list"' in html
    assert 'id="launch-session"' in html
    assert 'id="workbench-chrome"' in html
    assert "we'll build this out later" in html.lower() or "we&rsquo;ll build this out later" in html.lower()
    assert 'src="rune-mascot-greet.png"' in html  # whole-mascot greeting
    assert 'class="launch-kicker"' not in html  # no PBI Companion eyebrow
    assert "launch-splash-brand" not in html  # splash is logo + bar only
    assert "Getting ready" not in html
    assert (REPO / "interface" / "shared" / "rune-mascot-greet.png").is_file()
    css = (WORKBENCH_SRC / "workbench.css").read_text(encoding="utf-8")
    assert ".launch-splash" in css and ".launch-welcome" in css
    assert "z-index: 100" in css  # splash above welcome/workbench
    assert "launch-ring-spin" in css and "launch-spark-drift" in css
    ts = _workbench_ts_corpus()
    boot_ts = _workbench_ts_file("workbench.ts")
    assert "DEFAULT_SPLASH_MS = 5000" in ts
    assert "DEMO_OPEN_PROJECTS" in ts
    assert "discoverOpenProjects" in ts
    assert "list_open_projects" in ts  # bridge hook name
    assert "launchSession" in ts and "markLoadReady" in ts
    assert "enterTakeover" in ts
    assert "sessionOpenerFor" in ts or "SESSION_OPENER" in ts
    # Launch session must open full-size Rune chat (takeover), not Standards-first only
    launch_fn = boot_ts.split("function launchSession", 1)[1].split("function markLoadReady", 1)[0]
    assert "enterTakeover()" in launch_fn
    # Launch must bind History to the launched project (same path as connectSessionFile).
    assert "loadHistoryForConnectedFile" in launch_fn
    persona = (REPO / "docs" / "rune-persona.md").read_text(encoding="utf-8")
    assert "session-opener:begin" in persona and "session-opener:end" in persona
    assert "System Persona: Rune" in persona
    assert (WORKBENCH_SRC / "src" / "session-opener.generated.ts").is_file()
    assert 'id="rune-expand"' in html and 'id="rune-edge"' in html
    from shell.discovery import DEMO_OPEN_PROJECTS
    from shell.workbench import workbench_functions, workbench_page_config
    from shell.chat import ChatApp, parse_args
    from shell.reporter import Reporter

    opts = parse_args(["--demo"])
    opts.force_splash = False
    cfg = workbench_page_config(opts)
    assert cfg["demo"] is True
    assert cfg["pbiMode"] == "demo"
    assert len(cfg["openProjects"]) >= 2
    assert cfg["openProjects"][0]["name"] == "Contoso Sales"
    assert "Contoso" in DEMO_OPEN_PROJECTS[0]["path"]
    assert 'id="launch-projects-refresh"' in html
    assert 'id="launch-demo-badge"' in html
    assert "Open a model in Power BI Desktop" in html
    opts_force = parse_args(["--demo"])
    opts_force.force_splash = True
    forced = workbench_page_config(opts_force)
    assert forced["readyDelayMs"] >= 5000
    assert forced["splashThresholdMs"] == 5000
    app = ChatApp(session=object(), reporter=Reporter(None))
    names = [fn.__name__ for fn in workbench_functions(app, opts)]
    assert "list_open_projects" in names
    assert "connect_open_project" in names
    assert "get_model_inventory" in names
    assert "send" in names and "undo" in names
    # Live profile config must not seed Contoso stand-ins into the page.
    live_opts = parse_args(["--profile", "endpoint.json"])
    live_cfg = workbench_page_config(live_opts)
    assert live_cfg["pbiMode"] == "live" and live_cfg["openProjects"] == []


def test_model_health_chip_and_offline_export_align():
    """Bugbot: Health chip is Health-stage + Model tab only; offline export matches report type."""
    html = (WORKBENCH_SRC / "strict.html").read_text(encoding="utf-8")
    health_ts = _workbench_ts_file("health-efficiency.ts")
    runtime_ts = _workbench_ts_file("workbench-runtime.ts")
    mh = _workbench_ts_file("model-health.ts")
    assert 'class="chat-suggestion chat-suggestion--health"' in html
    assert 'hidden>Generate maintenance plan</button>' in html
    select_fn = health_ts.split("function selectHealthTab", 1)[1].split("function fmtTok", 1)[0]
    assert 'current === "health" && tab === "model"' in select_fn
    assert 'syncHealthChatSuggestions(tab === "model")' not in select_fn
    switch_fn = runtime_ts.split("function switchStage", 1)[1].split("function hidePropose", 1)[0]
    assert "syncHealthChatSuggestions(false)" in switch_fn
    assert "function offlineOverviewMarkdown" in mh
    assert "function offlineOverviewJson" in mh
    assert "offlineOverviewMarkdown(dash, report)" in mh
    assert "offlineOverviewJson(dash, report)" in mh
    # Must not still dump executive Markdown / whole dashboard for every type.
    assert "offlineExecutiveMarkdown(dash)" not in mh
    assert "JSON.stringify(dash, null, 2)" not in mh.split("wireModelHealthExports", 1)[1]
    assert "report_type: kind" in mh
    assert "Maintenance Action Plan" in mh
    assert "Health History Summary" in mh


def test_custom_chat_rune_usage_keeps_approval_lock():
    """RUNE_USAGE is metadata only — must not clear waitingCard/busy while an interrupt is pending."""
    text = (CHAT_SRC / "src" / "custom.ts").read_text(encoding="utf-8")
    assert 'ev.type === "RUNE_USAGE"' in text
    block = text.split('ev.type === "RUNE_USAGE"', 1)[1].split('ev.type === "RUN_FINISHED"', 1)[0]
    assert "waitingCard = false" not in block
    assert "setBusy(false)" not in block
    assert "usage-footer" in block


def test_markdown_source_forbids_anchor_tags_and_href():
    text = (CHAT_SRC / "src" / "markdown.ts").read_text(encoding="utf-8")
    assert 'FORBID_TAGS: ["a"]' in text or "FORBID_TAGS: ['a']" in text
    assert "FORBID_ATTR" in text and "href" in text
    assert "linkAsText" in text
    assert re.search(r"link\s*\([^)]*\)\s*\{[^}]*linkAsText", text, re.S)


def test_marked_link_renderer_emits_no_anchor(tmp_path: Path):
    """Offline regression: marked with our link rule never produces <a href> (prompt-injected URLs)."""
    script = CHAT_SRC / "check_markdown_safety.mjs"
    assert script.is_file()
    result = subprocess.run(
        ["node", str(script)],
        cwd=str(REPO / "interface"),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ok" in result.stdout
