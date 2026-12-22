# Ollama repair workflow: v3 diagnostic update

## Why this update exists

An unchanged `corrected_rtl` response from the local model was being classified as
`ModelError` and shown as an Ollama connection issue. In v2, `PatchRejected` inherits
`ValueError`, and an overly broad `except ValueError` in `propose_fix` caught it.
The runner would therefore stop early rather than attempt the remaining repair strategy.

This update:
1. Separates model-request and JSON-parsing errors from semantic patch rejection.
2. Keeps the existing substring and full-module protocols.
3. Adds a third, *line-edit* repair protocol for `--max-attempts 3` or higher.
4. Persists the model's raw structured response as
   `.veritrust/runs/<run-id>/attempt_<n>.ollama_response.json` before validation.
5. Keeps the simulator and read-only testbench as the final arbiter of patch success.

## Install over your existing local checkout

The ZIP contains only changed source and tests under a `veritrust-ai/` directory.

```bash
cd ~/Downloads/veritrust-ai
source .venv/bin/activate
cp src/veritrust/ollama.py src/veritrust/ollama.py.v2.backup
cp src/veritrust/runner.py src/veritrust/runner.py.v2.backup
unzip -o ~/Downloads/VeriTrust_Ollama_Diagnostics_v3.zip -d ~/Downloads
python -m pip install -e '.[dev]'
python -m pytest -q
```

Then exercise the previously failing case:

```bash
veritrust demo --case arbiter_priority_flip --agent ollama --model qwen2.5-coder:7b --max-attempts 3
```

## Diagnose an unresolved attempt

The model output will be in the printed run directory. Inspect:

```bash
ls -1 .veritrust/runs/<run-id>/
cat .veritrust/runs/<run-id>/attempt_2.ollama_response.json
cat .veritrust/runs/<run-id>/attempt_3.ollama_response.json
veritrust show <run-id>
```

Not every attempt produces every artifact: a proposal rejected before simulation
will not have an `attempt_<n>.v` or `.log` file.

## Evaluation ethics and scope

- A verified repair passes *this benchmark's independent simulator checks*; it is
  not a proof of correctness for arbitrary RTL.
- The `rules` backend is a mutation-specific control and should not be reported
  as agentic-LLM performance.
- Do not modify the fixtures/testbench in order to obtain a passing evaluation.
- No model success is guaranteed. Report success and failure rates across repeated
  trials, including attempts rejected as syntactically valid but semantically inert.
