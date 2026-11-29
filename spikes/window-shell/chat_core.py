"""T-04, step 2: the chat core behind the window. No window code here, so it also runs in plain tests.

The conversation itself is the product core's `companion.session.Session` (promoted from this spike, T-12). This
file adds what only the spike needs:
- A stand-in for Claude streams a reply at a steady pace, then proposes one change: creating a measure.
- The rig's fake Power BI MCP server runs as a separate process over stdio, started once for the whole conversation.
- The stand-in model is Pydantic AI's FunctionModel, so nothing opens a network connection.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
CORE = HERE.parent.parent / "core"  # the Python core, and the rig's fake Power BI MCP server
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))

from pydantic_ai import Agent, DeferredToolRequests  # noqa: E402
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel  # noqa: E402

from companion.governance import GovernanceHooks, GovernedToolset  # noqa: E402
from companion.session import Outbox, Session  # noqa: E402,F401  (Outbox is re-exported for the steps' pages)
from rig.fake_policy import RigGovernance  # noqa: E402
from rig.scenario import pbi_toolset, read_log  # noqa: E402

# Made-up text about a made-up Contoso model: no real model content (workboard rules).
SENTENCES = (
    "The Contoso sales model has a Sales table and tables for Date, Product, Store and Customer.",
    "Total Sales adds up the Amount column, and Gross Margin takes the cost away from it.",
    "Most report pages filter by fiscal quarter, so the Date table marks the fiscal years.",
    "A measure for sales by region sums Amount and follows the relationship to Store.",
    "Returns are stored as negative amounts, which a separate measure can pick out.",
    "The Product table groups items into categories and subcategories for the visuals.",
    "Budget figures arrive monthly, so they relate to the Date table at month level.",
    "A new measure belongs in the Sales table, next to the measures it builds on.",
)

# The change each turn proposes, in the fake server's shape: one tool per object type, with an operation.
CHANGES = (
    {"operation": "create", "name": "Sales by Region", "table": "Sales", "expression": "SUM(Sales[Amount])"},
    {"operation": "create", "name": "Returns", "table": "Sales",
     "expression": "CALCULATE(SUM(Sales[Amount]), Sales[Amount] < 0)"},
)


# Markdown the way Claude writes it, for step 4's chat pages: a heading, a list and a DAX code block. Made up.
MARKDOWN_OPENING = ["### ", "What ", "I ", "found\n\n"]
MARKDOWN_LIST = ["\n\n- ", "**Sales** ", "holds ", "the ", "amounts\n", "- ", "**Store** ", "holds ", "the ",
                 "regions\n", "- ", "`Date` ", "marks ", "the ", "fiscal ", "years\n\n"]
# A hostile line, as a prompt-injected reply might carry it: the pages must show it as text or drop it, never run it.
MARKDOWN_HOSTILE = ["\n\n<img src=\"data:image/png;base64,AAAA\" onerror=\"window.__pwned=(window.__pwned||0)+1\"> ",
                    "<script>window.__pwned=(window.__pwned||0)+1</script>\n\n"]
MARKDOWN_CODE = ["\n\n```dax\n", "Sales by Region =\n", "    CALCULATE (\n", "        SUM ( Sales[Amount] ),\n",
                 "        ALLEXCEPT ( Store, Store[Region] )\n", "    )\n", "```\n\n"]


def reply_pieces(turn: int, words: int, markdown: bool = False) -> list[str]:
    """The reply for a turn, one word per streamed piece, with a paragraph break every four sentences.

    With markdown, the reply opens with a heading and carries a list and a DAX code block, streamed in pieces
    like the rest, so a page has to render markdown that arrives half-finished.
    """
    pieces: list[str] = []
    sentence = turn  # each turn starts on a different sentence
    while len(pieces) < words:
        text = SENTENCES[sentence % len(SENTENCES)]
        sentence += 1
        pieces += [word + " " for word in text.split()]
        if sentence % 4 == 0:
            pieces[-1] = pieces[-1].rstrip() + "\n\n"
    pieces = pieces[:words]
    if markdown:
        third = len(pieces) // 3
        pieces = (MARKDOWN_OPENING + pieces[:third] + MARKDOWN_LIST + MARKDOWN_HOSTILE + pieces[third:2 * third]
                  + MARKDOWN_CODE + pieces[2 * third:])
    pieces.append("I will propose the change now.")
    return pieces


def closing_pieces(outcome: Any) -> list[str]:
    """What the stand-in says once the change ran, or once you declined it."""
    content = outcome.content if isinstance(outcome.content, str) else json.dumps(outcome.content, default=str)
    if '"ok": true' in content or '"ok":true' in content:
        text = "Done. The measure is in the model, and the change is in the audit log."
    else:
        text = "Understood. I left the model unchanged."
    return [word + " " for word in text.split()]


def proposed_change(turn: int) -> dict[str, Any]:
    return dict(CHANGES[turn - 1]) if turn <= len(CHANGES) else {"operation": "create", "name": f"Probe {turn}"}


def stand_in_model(words: int, rate: float, markdown: bool = False) -> FunctionModel:
    """A stand-in for Claude: streams `words` words at `rate` words a second, then proposes a change.

    Each piece is due at a fixed time from the start, so the pace holds even where the system timer is coarse
    (about 15.6 ms on Windows): a late piece is followed by the next one at once, as a real stream catches up.
    """

    async def stream(messages: list[Any], info: AgentInfo):
        loop = asyncio.get_running_loop()
        parts = getattr(messages[-1], "parts", [])
        outcome = next((p for p in reversed(parts) if p.part_kind in ("tool-return", "retry-prompt")), None)
        turn = sum(1 for m in messages for p in getattr(m, "parts", []) if p.part_kind == "user-prompt")
        pieces = closing_pieces(outcome) if outcome is not None else reply_pieces(turn, words, markdown)
        started = loop.time()
        for index, piece in enumerate(pieces):
            wait = started + index / rate - loop.time()
            if wait > 0:
                await asyncio.sleep(wait)
            yield piece
        if outcome is None:
            yield {0: DeltaToolCall(name="measure_operations", json_args=json.dumps(proposed_change(turn)),
                                    tool_call_id=f"call-{turn}")}

    return FunctionModel(stream_function=stream)


class ChatCore(Session):
    """The spike's conversation: the product's session with the stand-in model and the rig's fake server."""

    def __init__(self, log_path: Path, *, words: int = 400, rate: float = 50.0, markdown: bool = False) -> None:
        self.log_path = log_path
        gov = RigGovernance()
        agent = Agent(stand_in_model(words, rate, markdown), output_type=[str, DeferredToolRequests],
                      toolsets=[GovernedToolset(wrapped=pbi_toolset(log_path), gov=gov)],
                      capabilities=[GovernanceHooks(gov=gov)],
                      instructions="You edit a Power BI semantic model using the tools provided.")
        super().__init__(agent, gov)

    def writes(self) -> list[dict[str, Any]]:
        """What the fake Power BI server actually changed."""
        return [entry for entry in read_log(self.log_path) if entry["kind"] == "write"]

    def summary(self) -> dict[str, Any]:
        return {**super().summary(),
                "writes": [{"operation": w["operation"], "name": w["name"]} for w in self.writes()]}
