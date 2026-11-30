"""Offline demo conversation: product Session with a stand-in Claude and the Contoso fake (no network).

Promoted from spikes/window-shell/chat_core.py. Used by `python -m shell --demo` and shell tests that need a
streaming Session without a key.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from pydantic_ai import Agent, DeferredToolRequests
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel

HERE = Path(__file__).resolve().parent
CORE = HERE.parent / "core"
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))

from companion.governance import GovernanceHooks, GovernedToolset  # noqa: E402
from companion.session import Session  # noqa: E402
from rig.fake_policy import RigGovernance  # noqa: E402
from rig.scenario import pbi_toolset, read_log  # noqa: E402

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

CHANGES = (
    {"operation": "create", "name": "Sales by Region", "table": "Sales", "expression": "SUM(Sales[Amount])"},
    {"operation": "create", "name": "Returns", "table": "Sales",
     "expression": "CALCULATE(SUM(Sales[Amount]), Sales[Amount] < 0)"},
)

MARKDOWN_OPENING = ["### ", "What ", "I ", "found\n\n"]
MARKDOWN_LIST = ["\n\n- ", "**Sales** ", "holds ", "the ", "amounts\n", "- ", "**Store** ", "holds ", "the ",
                 "regions\n", "- ", "`Date` ", "marks ", "the ", "fiscal ", "years\n\n"]
MARKDOWN_HOSTILE = ["\n\n<img src=\"data:image/png;base64,AAAA\" onerror=\"window.__pwned=(window.__pwned||0)+1\"> ",
                    "<script>window.__pwned=(window.__pwned||0)+1</script>\n\n"]
MARKDOWN_CODE = ["\n\n```dax\n", "Sales by Region =\n", "    CALCULATE (\n", "        SUM ( Sales[Amount] ),\n",
                 "        ALLEXCEPT ( Store, Store[Region] )\n", "    )\n", "```\n\n"]


def reply_pieces(turn: int, words: int, markdown: bool = False) -> list[str]:
    pieces: list[str] = []
    sentence = turn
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
    content = outcome.content if isinstance(outcome.content, str) else json.dumps(outcome.content, default=str)
    if '"ok": true' in content or '"ok":true' in content:
        text = "Done. The measure is in the model, and the change is in the audit log."
    else:
        text = "Understood. I left the model unchanged."
    return [word + " " for word in text.split()]


def proposed_change(turn: int) -> dict[str, Any]:
    return dict(CHANGES[turn - 1]) if turn <= len(CHANGES) else {"operation": "create", "name": f"Probe {turn}"}


def stand_in_model(words: int, rate: float, markdown: bool = False) -> FunctionModel:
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


class DemoSession(Session):
    """Product Session with the stand-in model and the invent-shape Contoso fake (offline)."""

    def __init__(self, log_path: Path, *, words: int = 400, rate: float = 50.0, markdown: bool = True,
                 data_root_path: Path | str | None = None, file_key: str = "default") -> None:
        self.log_path = log_path
        gov = RigGovernance()
        toolset = pbi_toolset(log_path)
        agent = Agent(stand_in_model(words, rate, markdown), output_type=[str, DeferredToolRequests],
                      toolsets=[GovernedToolset(wrapped=toolset, gov=gov)],
                      capabilities=[GovernanceHooks(gov=gov)],
                      instructions="You edit a Power BI semantic model using the tools provided.")
        # mcp= the raw toolset so Session.undo can reverse without a second approval card (row 51).
        super().__init__(agent, gov, data_root_path=data_root_path, file_key=file_key, mcp=toolset)

    def writes(self) -> list[dict[str, Any]]:
        return [entry for entry in read_log(self.log_path) if entry["kind"] == "write"]

    def summary(self) -> dict[str, Any]:
        return {**super().summary(),
                "writes": [{"operation": w["operation"], "name": w["name"]} for w in self.writes()]}
