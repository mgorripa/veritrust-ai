# v5: Independent FIFO acceptance-decision trace

## Why

The Qwen 7B baseline reported 3/6 verified repairs. The two FIFO failures were
misdiagnosed as occupancy counter-update bugs. The observed first failing cycle
instead disagreed at the input acceptance gate (`do_write`). Earlier versions
passed only the occupancy assertion and retry text to the model.

## What this update does

For FIFO failures with a known first failing cycle, `veritrust.runner` reconstructs
the **previously verified** reference occupancy and the **current-cycle stimulus**
from the independent benchmark vectors. A deliberately restricted boolean
evaluator reads the source's `do_read`/`do_write` expressions (only `!`, `&&`,
`||`, parentheses, named 1-bit signals, and literal `1'b0`/`1'b1`). It calculates
whether the source accepts read/write operations at that exact edge and contrasts
that with the expected abstract FIFO contract.

For a mismatch, it emits a narrow causal statement such as:

- prior occupancy 4, read_en=1, write_en=1: contract accepts both; source refuses write;
- prior occupancy 4, read_en=0, write_en=1: contract refuses write; source accepts it.

This does **not** provide a corrected RTL patch, select a mutation-specific rule,
or modify the testbench. It is oracle-assisted, family-specific debugging
information. The independent Icarus simulation remains the pass/fail authority.

The evidence is retained under `report.json` as `evidence.fifo_decision_trace`.
Failed candidate patches that get through compilation and simulation also produce
`attempt_N.diagnostics.json` and feed a fresh candidate-specific trace to the
next model retry. Unsupported source expressions yield no trace.

## Scope and limitations

- Supported: `fifo4` fixture's first observed failing edge and simple boolean
  acceptance gates. This is **not** a general SystemVerilog interpreter, logic
  synthesis, formal equivalence checker, or safety guarantee.
- The previous state is justified only because the simulator halted at the
  *first* failed step and the prior vectors passed.
- New diagnostics must not be compared as if they were unaided agent capability.
  Compare v4 (oracle-assisted arbiter) vs v5 (oracle-assisted arbiter + FIFO),
  preserving dataset and model, and label assistance.
- No live Ollama result was verified in the artifact-development environment.
  Test on the user's Mac using the installed Ollama model and Icarus Verilog.

## Install on an existing v4 working tree

```bash
cd ~/Downloads/veritrust-ai
source .venv/bin/activate
unzip -o ~/Downloads/VeriTrust_Causal_Diagnostics_v5.zip -d ~/Downloads
python -m pip install -e '.[dev]'
python -m pytest -q
veritrust demo --case fifo_full_drop --agent ollama --model qwen2.5-coder:7b --max-attempts 3
```

Then inspect `veritrust show RUN_ID` and `evidence.fifo_decision_trace`
for what the agent actually received. Do not expect guaranteed model success.
