from pathlib import Path

from veritrust.memory import Memory


def test_forgetting_is_source_aware_and_auditable(tmp_path: Path):
    m = Memory(tmp_path / "memory.db")
    m.add(subject="fifo", content="FIFO full is 4", source_name="spec.md",
          source_content="full at 4", volatility="slow", now=0)
    assert m.recall(subject="fifo", current_sources={"spec.md": "full at 4"}, now=50)
    assert not m.recall(subject="fifo", current_sources={"spec.md": "full at 8"}, now=51)
    assert any(e["event"] == "forgotten" for e in m.audit())


def test_fast_memory_expires_on_recall(tmp_path: Path):
    m = Memory(tmp_path / "memory.db")
    m.add(subject="policy", content="price 2", source_name="p", source_content="price 2", volatility="fast", now=0)
    assert not m.recall(subject="policy", current_sources={"p": "price 2"}, now=24*3600+1)
    assert "freshness" in m.audit()[0]["reason"]


def test_contradictions_are_superseded_not_silently_merged(tmp_path: Path):
    m = Memory(tmp_path / "memory.db")
    m.add(subject="setting", content="old", source_name="doc", source_content="old", now=1)
    m.add(subject="setting", content="new", source_name="doc", source_content="new", now=2)
    assert len(m.recall(subject="setting", current_sources={"doc": "new"}, now=3)) == 1
    assert any(e["event"] == "superseded" for e in m.audit())
    summary = m.consolidate()
    assert summary["stale_or_duplicate_facts_removed"] == 1
    assert summary["audit_events_preserved"] >= 1
