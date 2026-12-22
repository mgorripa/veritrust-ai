"""Regression checks for local LLM no-op handling and third repair strategy."""
import hashlib
import io
import json

import pytest

from veritrust.fixtures import get_case
from veritrust.ollama import ModelError, line_edit_proposal, propose_fix
from veritrust.patches import PatchProposal, PatchRejected, RULES, apply_patch
from veritrust.runner import Runner
from veritrust.simulator import SimulationResult
from veritrust.workspace import Workspace


def test_line_edit_fixes_priority_without_hand_written_rules():
    case = get_case('arbiter_priority_flip')
    proposal = line_edit_proposal(
        case.source, 3,
        "    assign grant = req[0] ? 2'b01 : (req[1] ? 2'b10 : 2'b00);",
        'Source selects req1 in tie; change decision precedence to req0.',
        'unit-test')
    assert apply_patch(case.source, proposal) == case.source.replace(RULES[case.id].old, RULES[case.id].new)


def test_line_edit_cannot_modify_module_interface_or_noop():
    case = get_case('arbiter_priority_flip')
    with pytest.raises(PatchRejected, match='module'):
        line_edit_proposal(case.source, 2, 'module bad();', 'bad', 'unit-test')
    with pytest.raises(PatchRejected, match='identical'):
        line_edit_proposal(case.source, 3, case.source.splitlines()[2], 'no change', 'unit-test')


def test_unchanged_model_output_is_patch_rejected_not_model_error(monkeypatch, tmp_path):
    from veritrust import ollama
    case = get_case('arbiter_priority_flip')
    response = {'message': {'content': json.dumps({'corrected_rtl': case.source,
        'explanation': 'No functional change'})}, 'done_reason': 'stop', 'eval_count': 30}
    monkeypatch.setattr(ollama.urllib.request, 'urlopen', lambda req, timeout: io.BytesIO(json.dumps(response).encode()))
    trace = tmp_path / 'attempt_2.ollama_response.json'
    with pytest.raises(PatchRejected, match='identical RTL'):
        propose_fix(source=case.source, full_spec=case.specification,
                    spec_highlights=[], failure='req=3 expected grant=1 got=2',
                    model='test', format_mode='full_module', response_artifact=trace)
    data = json.loads(trace.read_text())
    assert data['format_mode'] == 'full_module'
    assert json.loads(data['content'])['corrected_rtl'] == case.source


def test_line_edit_protocol_sends_numbered_source_and_converts_model_result(monkeypatch):
    from veritrust import ollama
    case = get_case('arbiter_priority_flip')
    observed = {}
    response = {'message': {'content': json.dumps({
        'target_line': 3,
        'replacement_line': "    assign grant = req[0] ? 2'b01 : (req[1] ? 2'b10 : 2'b00);",
        'explanation': 'req0 must be tested before req1'
    })}}
    def fake_open(request, timeout):
        observed.update(json.loads(request.data))
        return io.BytesIO(json.dumps(response).encode())
    monkeypatch.setattr(ollama.urllib.request, 'urlopen', fake_open)
    result = propose_fix(source=case.source, full_spec=case.specification,
                         spec_highlights=[], failure='req=3 expected grant=1 got=2',
                         model='test', format_mode='line_edit')
    assert '3:     assign grant' in observed['messages'][1]['content']
    assert observed['format']['required'] == ['target_line', 'replacement_line', 'explanation']
    assert apply_patch(case.source, result) == case.source.replace(RULES[case.id].old, RULES[case.id].new)


def test_runner_reaches_third_attempt_after_two_noops(monkeypatch, tmp_path):
    from veritrust import runner
    case = get_case('arbiter_priority_flip')
    modes = []
    def fake_sim(_family, rtl):
        good = "assign grant = req[0] ? 2'b01" in rtl
        out = 'VERITRUST_PASS all vectors\n' if good else 'ASSERT_FAIL step=3 arbitration expected=1 got=2\n'
        return SimulationResult(good, 'simulation', 0 if good else 1, None if good else 3,
                                None if good else 'ASSERT_FAIL step=3 arbitration expected=1 got=2',
                                100, out, hashlib.sha256(rtl.encode()).hexdigest(), 'c' * 64)
    def fake_propose(**kwargs):
        modes.append(kwargs['format_mode'])
        if kwargs['format_mode'] == 'substring':
            return PatchProposal(RULES[case.id].old, RULES[case.id].old, 'No change', 'test')
        if kwargs['format_mode'] == 'full_module':
            raise PatchRejected('Model returned identical RTL; no repair was proposed')
        return line_edit_proposal(case.source, 3,
            "    assign grant = req[0] ? 2'b01 : (req[1] ? 2'b10 : 2'b00);",
            'Tie grants requester zero instead of requester one', 'test')
    monkeypatch.setattr(runner, 'run_simulation', fake_sim)
    monkeypatch.setattr(runner, 'propose_fix', fake_propose)
    result = Runner(Workspace(tmp_path), model='test', max_attempts=3).run(case.id, agent='ollama')
    assert result['status'] == 'REPAIR_VERIFIED'
    assert modes == ['substring', 'full_module', 'line_edit']
    assert result['review']['decision'] == 'pending'
    assert len(result['attempts']) == 3
