# Architecture and design decisions

## Why a hardware scoreboard instead of a chatbot?

An agent creating Verilog and then declaring it correct proves little. This project intentionally separates the **generator/proposer** from a **fixed, independent evaluator**. The evaluator makes its own deterministic testbench from versioned Python state machines and inputs. Neither the Ollama system message nor the generated `PatchProposal` has a route to modify the fixture manifest, oracle vectors or generated testbench.

## State model

`INITIALIZED → NO_DEFECT_DETECTED | DEFECT_OBSERVED | SIMULATOR_UNAVAILABLE`

From `DEFECT_OBSERVED → UNRESOLVED | REPAIR_FAILED | REPAIR_VERIFIED`

From `REPAIR_VERIFIED → pending → approved | rejected`

Exports are allowed only when the report contains `REPAIR_VERIFIED` plus `approved`, the source hash still matches and the candidate SHA256 recomputes from the approved diff. A reviewer must supply a meaningful written rationale. No change to original source fixtures occurs.

## Evidence schema

Every run has a random 12-hex-character `run_id`, independently computed source/testbench SHA256 values, complete raw simulator logs, bounded summaries, failure step and artifact manifest. A report contains `expected_defective` only as dataset metadata for evaluation; the runtime patch proposer is not given this label. The rules backend scans source for known motifs; it does not read a fixture's `rule` key.

Example artifact layout:

```text
.veritrust/runs/9d02b38ad91c/
  report.json
  baseline.log
  candidate.log      # only when candidate was executed
  candidate.v        # only when there was a candidate
  testbench.v
```

Raw logs are retained outside the LLM prompt; their hash is surfaced to show which logs were summarized. The compact log keeps decisive assertion failures and a few neighboring lines. Raw/compact byte ratios estimate context volume; they are not billed token counts.

## Independent state models

- FIFO: a length-four Python list models ordering, simultaneous read/write and overflow/underflow gating.
- Arbiter: a pure Python priority function checks all four request combinations repeatedly.
- Counter: a Python state variable checks reset/clear/enable ordering and overflow behavior.

Test vectors use fixed pseudo-random seeds, not runtime randomness. Failed assertions cause nonzero Verilog simulator exit status plus a machine-readable `ASSERT_FAIL step=...` line. The system checks both the status and the explicit `VERITRUST_PASS` sentinel, preventing a silent or prematurely terminated simulation from being mistaken for a pass.

## Agent backends

1. **`none`**: measure detection only, no attempt to repair.
2. **`rules`**: transparent exact-string known-pattern mutation baseline. Convenient for deterministic end-to-end CI; *not* a language model and deliberately not a fair estimate of generalization.
3. **`ollama`**: a locally hosted coding model proposes a minimal old/new edit. No claims of a repair pass without re-simulation.

Optional LangGraph orchestration uses the same `Runner.inspect` and `Runner.repair` functions as the framework-free path, making regression tests comparable. Optional MCP exposes bounded read/staged tools to external clients, but does not automatically approve patches.

## Deliberately excluded from this prototype

Industrial SystemVerilog/UVM, proprietary simulators, remote tool execution, untrusted multi-tenant workloads, authenticated team review, and formal verification. Adding any of these requires a substantially stronger security and test model than the toy research corpus. See `THREAT_MODEL.md`.
