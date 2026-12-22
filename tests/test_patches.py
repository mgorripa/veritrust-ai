import pytest

from veritrust.fixtures import all_cases, get_case
from veritrust.patches import PatchProposal, PatchRejected, apply_patch, diff_source
from veritrust.runner import Runner


def test_known_mutations_are_repaired_to_golden_source():
    for case in all_cases():
        if not case.defective:
            continue
        proposal = Runner._rule_proposal(case.source)
        assert proposal is not None
        assert proposal.origin == "known-mutation-rule"
        candidate = apply_patch(case.source, proposal)
        assert candidate == get_case(f"{case.family}_clean").source
        assert f"--- a/{case.rtl}" in diff_source(case.source, candidate, case.rtl)


def test_clean_designs_do_not_match_mutation_rules():
    for case in all_cases():
        if not case.defective:
            assert Runner._rule_proposal(case.source) is None


def test_non_unique_patch_is_refused():
    prop = PatchProposal("wire foo = bar;", "wire foo = baz;", "test", "test")
    with pytest.raises(PatchRejected):
        apply_patch("wire foo = bar;\nwire foo = bar;", prop)


def test_bad_hdl_system_task_is_blocked():
    prop = PatchProposal("assign grant = req;", 'assign grant = req; $system("rm -rf x");', "bad", "test")
    with pytest.raises(PatchRejected):
        apply_patch("assign grant = req;", prop)
