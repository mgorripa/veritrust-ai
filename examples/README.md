# What should a demonstrated run look like?

No fixed numbers or fake simulator success are checked into this repository.

After you install Icarus, run:

```bash
veritrust demo --case fifo_full_drop --agent rules
veritrust benchmark --agent rules --repeats 3 --output .veritrust/benchmark.json
```

Inspect `.veritrust/runs/<RUN_ID>/report.json`, `baseline.log`, `candidate.log`, and `testbench.v`, and publish measured benchmark evidence if it is reproducible. The independent testbench is generated from deterministic Python oracle models, not from an LLM prompt.
