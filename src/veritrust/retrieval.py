"""Token-aware local document retrieval with traceable sentence highlighting."""
from __future__ import annotations

import math
import re
from collections import Counter


def terms(value: str) -> list[str]:
    return re.findall(r"[a-z][a-z0-9_]*|\d+", value.lower())


def sentence_chunks(doc: str) -> list[str]:
    return [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+|\n+", doc)
            if len(sentence.strip()) >= 15 and not sentence.strip().startswith("#")]


def retrieve_relevant(spec: str, query: str, limit: int = 3) -> list[dict]:
    chunks = sentence_chunks(spec)
    q = Counter(terms(query))
    if not q:
        return []
    scored = []
    for i, sentence in enumerate(chunks):
        counts = Counter(terms(sentence))
        overlap = sum(min(counts[w], n) * math.log(2.0 + len(w)) for w, n in q.items())
        scored.append((overlap / math.sqrt(1 + sum(counts.values())), i, sentence))
    scored.sort(key=lambda x: (-x[0], x[1]))
    chosen = [(score, i, sentence) for score, i, sentence in scored[:limit] if score > 0]
    if not chosen:
        chosen = scored[:min(1, limit)]
    return [{"source": "specification", "sentence_index": i, "score": round(score, 4), "text": sentence}
            for score, i, sentence in chosen]


def compact_log(raw: str, budget_chars: int = 1100) -> dict:
    """Never send entire simulator streams through the model context.

    Retains failure, compiler diagnostics and last useful lines. The raw log is
    kept separately as an immutable-ish artifact with its SHA256 checksum.
    """
    import hashlib

    lines = raw.splitlines()
    important = [line for line in lines if any(key in line.lower() for key in
                 ("assert_fail", "error:", "warning:", "timeout", "veritrust_pass"))]
    context = lines[max(0, len(lines)-4):]
    seen = set()
    selected = []
    for line in important + context:
        if line not in seen:
            seen.add(line)
            selected.append(line)
    summary = "\n".join(selected)
    if len(summary) > budget_chars:
        summary = summary[:budget_chars] + "\n[TRUNCATED]"
    raw_bytes = len(raw.encode("utf-8"))
    summary_bytes = len(summary.encode("utf-8"))
    return {"summary": summary, "raw_bytes": raw_bytes, "compact_bytes": summary_bytes,
            "estimated_raw_tokens": (raw_bytes+3)//4, "estimated_compact_tokens": (summary_bytes+3)//4,
            "sha256": hashlib.sha256(raw.encode()).hexdigest(),
            "note": "Tokens are rough byte/4 estimates, not provider-billed counts."}
