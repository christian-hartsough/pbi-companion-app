"""T-30 slice A: audit events on disk with redaction and session id."""

from __future__ import annotations

from companion.governance.audit import AuditLog, read_jsonl, redact_value


def test_audit_jsonl_survives_reopen(tmp_path):
    first = AuditLog(session_id="sess-1", root=tmp_path, redaction="metadata")
    first.add(event="decision", call_id="c1", tool="measure_operations", operation="create",
              mode="standard", tier=1, approved_flag=True)
    first.add(event="outcome", call_id="c1", tool="measure_operations", operation="create",
              status="ok", reason="", duration_ms=1.2)
    path = first.path
    assert path is not None and path.exists()

    lines = read_jsonl(path)
    assert len(lines) == 2
    assert lines[0]["session_id"] == "sess-1"
    assert lines[0]["event"] == "decision"
    assert lines[1]["event"] == "outcome"
    assert lines[0]["hash"] and lines[1]["prev_hash"] == lines[0]["hash"]

    # A new process-like instance reads the same lines.
    again = read_jsonl(tmp_path / "audit" / "sess-1.jsonl")
    assert [e["event"] for e in again] == ["decision", "outcome"]


def test_audit_metadata_redaction_strips_dax(tmp_path):
    log = AuditLog(session_id="sess-2", root=tmp_path, redaction="metadata")
    log.add(event="decision", call_id="c1", tool="measure_operations", operation="update",
            expression="SUM(Sales[Amount])", definitions=[{"expression": "1"}],
            table="Sales", name="Total Sales")
    stored = log.events[0]
    assert "SUM(Sales[Amount])" not in str(stored["expression"])
    assert stored["expression"].startswith("<redacted:")
    assert stored["table"] == "Sales"
    assert stored["name"] == "Total Sales"
    assert "SUM(Sales[Amount])" not in path_text(tmp_path / "audit" / "sess-2.jsonl")

    full = redact_value({"expression": "SUM(X)"}, "full")
    assert full["expression"] == "SUM(X)"


def path_text(path) -> str:
    return path.read_text(encoding="utf-8")


def test_audit_all_paired_with_disk_backend(tmp_path):
    log = AuditLog(session_id="sess-3", root=tmp_path)
    log.add(event="decision", call_id="a", tool="t", operation="create")
    log.add(event="outcome", call_id="a", tool="t", operation="create", status="ok")
    log.add(event="stop", call_id="-", status="output_limit")  # ignored by pairing
    assert log.all_paired() is True

    log.add(event="decision", call_id="b", tool="t", operation="update")
    assert log.all_paired() is False
    log.add(event="outcome", call_id="b", tool="t", operation="update", status="ok")
    assert log.all_paired() is True


def test_audit_skips_malformed_trailing_line(tmp_path):
    path = tmp_path / "audit" / "sess-4.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text('{"event": "decision", "call_id": "a"}\n{"event": "outcom', encoding="utf-8")
    events = read_jsonl(path)
    assert len(events) == 1
    assert events[0]["event"] == "decision"
