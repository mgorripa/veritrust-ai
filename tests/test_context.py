from veritrust.retrieval import compact_log, retrieve_relevant
from veritrust.router import select_tools


def test_retrieval_points_back_to_specification_sentences():
    spec = "Hardware reset makes count zero.\nWhen full, a simultaneous read and write is allowed.\nThe queue holds four items."
    result = retrieve_relevant(spec, "full simultaneous read write", limit=2)
    assert result and "simultaneous read" in result[0]["text"]
    assert isinstance(result[0]["sentence_index"], int)


def test_programmatic_log_compaction_preserves_failures():
    raw = "".join(f"TRACE step={i} count={i}\n" for i in range(1000)) + "ASSERT_FAIL step=999 wrong output\n"
    compact = compact_log(raw)
    assert "ASSERT_FAIL step=999" in compact["summary"]
    assert compact["raw_bytes"] > compact["compact_bytes"] * 10
    assert len(compact["sha256"]) == 64


def test_router_never_autoselects_write_capabilities():
    tools = select_tools("simulate hardware and validate fix, export patch")
    assert "simulate" in [t["name"] for t in tools]
    assert "export_patch" not in [t["name"] for t in tools]
    assert len(tools) <= 6
