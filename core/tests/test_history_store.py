"""Durable History Change Log per file_key under the app data root."""

from __future__ import annotations

from companion.governance.history_store import (
    MAX_HISTORY_PER_FILE,
    HistoryStore,
    sanitize_file_key,
)


def test_sanitize_file_key_rejects_path_traversal():
    assert sanitize_file_key("../etc/passwd") == "etc-passwd"
    assert sanitize_file_key("contoso-sales") == "contoso-sales"
    assert sanitize_file_key("") == "default"
    assert sanitize_file_key("..") == "default"


def test_history_store_round_trip_and_isolation(tmp_path):
    store = HistoryStore(tmp_path)
    assert store.load("file-a") == []
    assert store.exists("file-a") is False

    change = {
        "id": "chg-1",
        "objectKey": "measure:sales-amount",
        "title": "Sales Amount",
        "description": "Updated calculation logic",
        "kind": "measure",
        "source": "manual",
        "sourceLabel": "Manual",
        "status": "modified",
        "version": 1,
        "at": "2026-12-02T10:00:00-05:00",
        "author": "You",
        "changes": {"diff": "+ x", "properties": []},
        "impact": {"dependsOn": [], "affected": []},
        "validation": {"tests": "—", "standards": "—"},
        "detailsExtra": {},
    }
    result = store.save("file-a", [change])
    assert result["ok"] is True
    assert result["count"] == 1
    assert "history/file-a/ledger.json" in result["path"].replace("\\", "/")
    assert store.exists("file-a") is True
    assert store.load("file-a")[0]["id"] == "chg-1"
    assert store.load("file-b") == []


def test_history_store_caps_at_max_per_file(tmp_path):
    store = HistoryStore(tmp_path, max_per_file=5)
    changes = [{"id": f"chg-{i}", "title": str(i)} for i in range(12)]
    result = store.save("f", changes)
    assert result["count"] == 5
    loaded = store.load("f")
    assert len(loaded) == 5
    assert loaded[0]["id"] == "chg-0"
    assert loaded[-1]["id"] == "chg-4"


def test_history_store_default_cap_matches_constant(tmp_path):
    store = HistoryStore(tmp_path)
    assert store.max_per_file == MAX_HISTORY_PER_FILE
