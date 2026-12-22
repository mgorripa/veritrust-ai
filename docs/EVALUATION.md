# Evaluation protocol

## Do not claim results that were not measured

The repository includes [two user-supplied local experiment summaries](../results/README.md). These are **observed single-run outcomes**, not embedded synthetic scores and not the original simulator artifacts. To independently generate measurements, install `iverilog` and `vvp` and run:

```bash
veritrust benchmark --agent rules --repeats 3 --output .veritrust/rules.json
veritrust benchmark --agent none --repeats 3 --output .veritrust/no-repair.json
# Optional after installing Ollama and pulling a model:
veritrust benchmark --agent ollama --repeats 3 --output .veritrust/ollama.json
```

Do not compare the deterministic known-mutation rule scores with an LLM on held-out generalization claims. The former encodes repair templates precisely matching benchmark faults. A more meaningful evaluation should freeze a previously unseen test corpus and report which model variants were selected *before* it was inspected.

## Definitions

- `true_positive`: faulty fixture produced a simulator assertion failure.
- `false_positive`: clean fixture produced a simulator assertion failure.
- `detection_recall`: true positives divided by faulty trials.
- `false_positive_rate`: false positives divided by clean trials.
- `verified_repair_rate`: faulty trials where a patch passes independent simulator vectors divided by faulty trials.
- `log_reduction_fraction`: 1 - aggregate compact bytes / aggregate original bytes. **These are simulator-output bytes, not token-account charges.**
- `repeatability`: fraction of successful repairs in repeats of an injected-fault case.

A successful hardware simulation establishes passing this specific finite test suite, **not** correctness for all traces. Future extensions should use hidden independent suites, mutation families and formal assertions.

## Required extensions before claiming practical EDA agent qualification

1. Add a minimum of 50 held-out defects across different RTL blocks and difficulty levels.
2. Version training examples and keep evaluation cases inaccessible to the repair agent.
3. Isolate HDL compilation/runtime inside restricted non-root containers with a true execution sandbox.
4. Compare at least three models with constant prompts, attempt budgets and independent blind scoring.
5. Report confidence intervals and failures, including timeouts and hallucinated patches.
6. Add security tests for prompt injection in specification excerpts and simulator diagnostics.
7. Track accuracy per fault family and regression after agent/tool changes.

The CI action uploads actual simulation-backed `.json` and `.md` reports. If Icarus is unavailable locally, integration tests are skipped and the benchmark refuses to fabricate results.
