# Qwen 2.5 Coder 7B — final local v5 benchmark

**Observed 2026-12-22; manually transcribed from the user's completed macOS benchmark report.** This file is a record of that run, **not** the original raw JSON or full simulator artifacts. The published repository does not contain the local `.veritrust/runs/` evidence. Reproduce the benchmark before using these numbers for any external claim.

## Protocol

```bash
veritrust benchmark --agent ollama --model qwen2.5-coder:7b --max-attempts 3 --repeats 1 --output .veritrust/qwen7b_v5_final.json
```

- Evaluated **nine** built-in fixtures: six defective, three clean.
- Used one trial per case; **no multi-seed confidence interval** can be inferred.
- The initial defect-detection check is performed by a **separate reference-model simulator**, not by the LLM alone.
- Candidate patches are required to pass Icarus Verilog tests, but this is not formal verification.
- The v5 diagnostic is **oracle-assisted** for supported FIFO cases. Results do not measure unaided autonomous debugging.

## Recorded measurements

| Metric | Observed |
|---|---:|
| Detection recall | 6/6 (100%) |
| False-positive rate | 0/3 (0%) |
| Verified repair rate | **3/6 (50%)** |
| Raw simulator log bytes | 16,032 |
| Compacted log bytes | 1,224 |
| Log byte reduction | 92.37% |

**Log byte reduction is not measured LLM token reduction or savings on billed tokens.**

| Fixture | Known defect | Detected by simulator | LLM repair verified |
|---|---|---|---|
| fifo_clean | No | No | N/A |
| fifo_full_drop | Yes | Yes | **No** |
| fifo_overflow | Yes | Yes | **No** |
| arbiter_clean | No | No | N/A |
| arbiter_priority_flip | Yes | Yes | **No** |
| arbiter_multi_grant | Yes | Yes | **Yes** |
| counter_clean | No | No | N/A |
| counter_clear_priority | Yes | Yes | **Yes** |
| counter_missing_reset | Yes | Yes | **Yes** |

## Failure analysis

- **fifo_full_drop**: the model edited the occupancy update rather than allowing an accepted write alongside a full-state read. The simulator rejected the candidate.
- **fifo_overflow**: the model proposed a broader rewrite with pointer/count concerns. No verified repair was produced.
- **arbiter_priority_flip**: the model repeatedly retained requester-1-first ternary priority, sometimes claiming the original RTL matched the specification.

These observed failures are retained as negative results. There is no claim of improvement over the pre-v5 single-run baseline: the recorded repair rate remained **50%**. This is a small illustrative experiment, not production qualification, broad model ranking, or evidence of generalization.

## Reproduce or expand

Install `iverilog`, start Ollama with `qwen2.5-coder:7b` installed, and run the command above. The program writes local `.json` / `.md` aggregates and individual run traces under ignored `.veritrust/`. For more defensible research, freeze held-out tests first, run multiple seeds and models, and report uncertainty and exact environment versions.
