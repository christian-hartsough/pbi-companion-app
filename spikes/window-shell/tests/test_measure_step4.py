"""The step 4 checks that guard the page policy and the hostile line (T-04, B-07).

The first Windows run of step 4 passed `nothing_else_blocked` with 555 blocked inline-handler reports on our page's
strict run, because the check compared kinds of report, not counts. These tests are its positive control
(rule R-16): one report more than expected, of a kind we expect, must fail.
"""

from __future__ import annotations

import pytest

import measure_step4
from measure_step4 import EXPECTED_REPORTS, MARKS, verdicts


def run_with(ui: str, page: str, reports: dict | None, rendered: dict | None = None) -> dict:
    """The smallest run that verdicts() reads for these checks."""
    stats = {"ui": ui, "policy": {"eval_blocked": page == "strict", "violations": reports},
             "rendered": rendered or {}}
    return {"result": {"page": page, "page_stats": stats}}


@pytest.mark.parametrize(("ui", "page", "reports", "passes"), [
    ("custom", "strict", {"script-src": 1, "script-src-attr": 1}, True),          # exactly our two controls
    ("custom", "strict", {"script-src": 1, "script-src-attr": 555}, False),       # the first Windows run (B-07)
    ("custom", "strict", {"script-src": 1, "script-src-attr": 2}, False),         # one more of a kind we expect
    ("custom", "strict", {"script-src": 1}, False),                               # a control that didn't report
    ("custom", "strict", {"script-src": 1, "script-src-attr": 1, "img-src": 1}, False),  # a new kind
    ("assistant-ui", "strict", {"script-src": 2, "script-src-attr": 1}, True),    # our controls and zod's check
    ("assistant-ui", "strict", {"script-src": 3, "script-src-attr": 1}, False),   # one eval more than zod's
    ("custom", "normal", {}, True),                                               # no policy, no reports
    ("assistant-ui", "normal", {"script-src-attr": 1}, False),                    # any report on the normal page
    ("custom", "strict", None, False),                                            # no numbers: a broken run fails
])
def test_strict_check_counts_blocked_reports_not_just_kinds(ui, page, reports, passes):
    assert verdicts(run_with(ui, page, reports))["nothing_else_blocked"] is passes


def test_expected_reports_name_only_our_controls_and_zods_check():
    """Each page's allowance is our two controls; only assistant-ui's has one more, and it's the zod check."""
    controls = {"script-src": 1, "script-src-attr": 1}
    assert EXPECTED_REPORTS["custom"] == controls
    extra = {kind: EXPECTED_REPORTS["assistant-ui"][kind] - controls.get(kind, 0)
             for kind in EXPECTED_REPORTS["assistant-ui"]}
    assert {kind: n for kind, n in extra.items() if n} == {"script-src": 1}
    assert "allowsEval" in open(measure_step4.__file__, encoding="utf-8").read()  # the allowance names its source


@pytest.mark.parametrize(("shown", "passes"), [(MARKS["hostile_lines"], True), (0, False), (1, False), (None, False)])
def test_hostile_line_must_arrive_and_show_as_text(shown, passes):
    """A page that dropped the hostile line, or drew it as HTML, would show it as text 0 times, and fails."""
    rendered = {"hostile_shown_as_text": shown} if shown is not None else {}
    run = run_with("custom", "normal", {}, rendered)
    assert verdicts(run)["hostile_line_shown_as_text"] is passes
