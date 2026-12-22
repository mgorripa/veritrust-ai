# Oracle-grounded RTL repair (v4)

## Observed failure motivating this iteration

Qwen 2.5 Coder 7B repeatedly treated `req=2'b11` as an invalid stimulus for a fixed-priority, two-request arbiter—even though the specification explicitly requires granting requester 0. It then returned unchanged or indentation-only RTL. Independent simulation correctly rejected the proposals.

## What changed

1. **Reference evidence, not another prompt assertion.** For the combinational arbiter family, the runner obtains the complete four-input truth table from the existing independent scoreboard. For a simple supported outer ternary, it also evaluates the concrete condition for the failed input and reports the selected branch. This *is not* a general RTL interpreter and does not generate a repair.
2. **Preserve the evidence across retries.** The reference context is stored in `session.evidence.oracle_counterexample` and passed on every LLM attempt, independently of truncating prior attempt feedback.
3. **Filter empty progress.** A cheap whitespace-insensitive check prevents formatting-only RTL edits from being treated as meaningful repair attempts. This is a **heuristic, not semantic equivalence**: it does not prove logical equivalence and is not a substitute for simulation or formal checking.
4. **Slightly varied retries.** First attempt remains deterministic (`temperature=0`); later strategies use `temperature=0.2` to avoid repeating the same invalid answer verbatim. These settings are hypotheses, not benchmark-proven improvements.
5. **Do not silently fall back to fixture rules.** The `ollama` backend always uses model-generated patches; no `RULES` lookup is added. Independent verification remains the only success condition.

## Reproduce

```bash
python -m pytest -q
veritrust demo --case arbiter_priority_flip --agent ollama --model qwen2.5-coder:7b --max-attempts 3
```

For each new run, record the run ID. Inspect `veritrust show <run-id>` and `.veritrust/runs/<run-id>/attempt_*.ollama_response.json` to separate model errors from patch-application and simulator failures.

## Validity notes

- The truth table comes from the same independent reference oracle as the testbench; it is useful *diagnostic supervision*. Results under this oracle-grounded condition must be labeled as such and should not be compared to unassisted autonomous LLM repairs without noting the extra information.
- Python unit tests verify how evidence is built and delivered. They **do not** establish that Qwen repairs this example. Actual repair accuracy requires rerunning with Ollama and Icarus Verilog available.
- The source trace only handles a restricted literal outer-ternary pattern and intentionally does not pretend to implement full SystemVerilog semantics.
