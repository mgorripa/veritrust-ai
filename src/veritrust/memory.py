"""Source-verified memory with aging, contradiction suppression and audit trails."""
from __future__ import annotations

import hashlib
import sqlite3
import time
from pathlib import Path

LIFETIMES = {"fast": 24*3600, "slow": 30*24*3600, "permanent": None}


def sha(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()


class Memory:
    def __init__(self, db: Path):
        self.db = Path(db)
        self.db.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db) as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS facts (
              id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT NOT NULL,
              content TEXT NOT NULL, source_name TEXT NOT NULL,
              source_sha TEXT NOT NULL, volatility TEXT NOT NULL,
              created REAL NOT NULL, state TEXT NOT NULL DEFAULT 'active')""")
            conn.execute("""CREATE TABLE IF NOT EXISTS memory_events (
              id INTEGER PRIMARY KEY AUTOINCREMENT, fact_id INTEGER NOT NULL,
              event TEXT NOT NULL, reason TEXT NOT NULL, at REAL NOT NULL)""")

    def add(self, *, subject: str, content: str, source_name: str, source_content: str,
            volatility: str = "slow", now: float | None = None) -> int:
        if volatility not in LIFETIMES:
            raise ValueError("Volatility must be fast, slow, or permanent")
        timestamp = time.time() if now is None else now
        with sqlite3.connect(self.db) as conn:
            existing = conn.execute("SELECT id, content FROM facts WHERE subject=? AND state='active'",
                                    (subject,)).fetchall()
            for fact_id, prior in existing:
                if prior != content:
                    conn.execute("UPDATE facts SET state='superseded' WHERE id=?", (fact_id,))
                    conn.execute("INSERT INTO memory_events(fact_id,event,reason,at) VALUES (?,?,?,?)",
                                 (fact_id, "superseded", "New conflicting fact for same subject", timestamp))
                else:
                    conn.execute("UPDATE facts SET state='duplicate' WHERE id=?", (fact_id,))
                    conn.execute("INSERT INTO memory_events(fact_id,event,reason,at) VALUES (?,?,?,?)",
                                 (fact_id, "merged", "Duplicate content replaced by newer source verification", timestamp))
            cursor = conn.execute("INSERT INTO facts(subject,content,source_name,source_sha,volatility,created) VALUES (?,?,?,?,?,?)",
                                  (subject, content, source_name, sha(source_content), volatility, timestamp))
            return int(cursor.lastrowid)

    def recall(self, *, subject: str, current_sources: dict[str, str], now: float | None = None) -> list[dict]:
        timestamp = time.time() if now is None else now
        valid = []
        with sqlite3.connect(self.db) as conn:
            rows = conn.execute("SELECT id,content,source_name,source_sha,volatility,created FROM facts "
                                "WHERE subject=? AND state='active'", (subject,)).fetchall()
            for fact_id, content, source_name, source_hash, volatility, created in rows:
                source = current_sources.get(source_name)
                reason = None
                if source is None:
                    reason = "Source is not available at recall"
                elif sha(source) != source_hash:
                    reason = "Source changed since memory was written"
                elif LIFETIMES[volatility] is not None and timestamp-created > LIFETIMES[volatility]:
                    reason = "Memory exceeded its freshness policy"
                if reason:
                    conn.execute("UPDATE facts SET state='expired' WHERE id=?", (fact_id,))
                    conn.execute("INSERT INTO memory_events(fact_id,event,reason,at) VALUES (?,?,?,?)",
                                 (fact_id, "forgotten", reason, timestamp))
                else:
                    valid.append({"id": fact_id, "content": content, "source_name": source_name,
                                  "volatility": volatility, "age_seconds": int(timestamp-created)})
        return valid

    def consolidate(self) -> dict:
        with sqlite3.connect(self.db) as conn:
            removed = conn.execute("SELECT COUNT(*) FROM facts WHERE state!='active'").fetchone()[0]
            conn.execute("DELETE FROM facts WHERE state!='active'")
            events = conn.execute("SELECT COUNT(*) FROM memory_events").fetchone()[0]
        return {"stale_or_duplicate_facts_removed": removed, "audit_events_preserved": events}

    def audit(self) -> list[dict]:
        with sqlite3.connect(self.db) as conn:
            rows = conn.execute("SELECT fact_id,event,reason,at FROM memory_events ORDER BY id DESC").fetchall()
        return [dict(zip(("fact_id", "event", "reason", "at"), row)) for row in rows]
