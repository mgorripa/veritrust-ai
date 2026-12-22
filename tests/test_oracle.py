from veritrust.fixtures import all_cases, get_case
from veritrust.vectors import make_steps


def test_all_fixture_sources_and_specifications_are_nonempty():
    cases = all_cases()
    assert len(cases) == 9
    assert sum(c.defective for c in cases) == 6
    assert len({c.id for c in cases}) == len(cases)
    for case in cases:
        assert "module " in case.source
        assert len(case.specification) > 150
        assert get_case(case.id) == case


def test_fifo_directed_boundaries_are_covered():
    steps = make_steps("fifo")
    assert len(steps) > 100
    assert any(s.expected["full"] == 1 for s in steps)
    assert any(s.inputs["write_en"] and s.inputs["read_en"] and s.expected["full"] for s in steps)
    assert any(s.expected["empty"] == 1 for s in steps)
    assert any("rdata" in s.expected for s in steps)


def test_arbiter_tie_and_onehot_contract():
    steps = make_steps("arbiter")
    assert any(s.inputs["req"] == 3 and s.expected["grant"] == 1 for s in steps)
    assert all(s.expected["grant"] in {0, 1, 2} for s in steps)


def test_counter_priority_and_reset():
    steps = make_steps("counter")
    assert any(s.inputs["clear"] and s.inputs["enable"] and s.expected["count"] == 0 for s in steps)
    assert any(s.inputs["rst"] and s.expected["count"] == 0 for s in steps)
