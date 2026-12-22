<div align="center">

# VeriTrust AI

### Can an AI hardware-debugging agent *prove* its work?

**An evidence-first RTL verification agent, independent qualification harness, and human-review workbench.**

Python · Verilog · Icarus Verilog · Ollama (optional) · LangGraph (optional) · MCP (optional)

</div>

---

> **This is an independent learning/research project.** It is designed around problems that matter in agentic EDA: validation, tool efficiency, provenance, reproducibility, and meaningful review.

## Measured local experiment (2026-12-22)

A **single-run**, simulator-backed evaluation on nine built-in fixtures recorded **3 of 6 defective designs repaired (50%)** by local `qwen2.5-coder:7b`. All six built-in defects were detected by the independent reference-model simulator, and none of the three clean controls was flagged. Programmatic log compacting reduced measured simulator-log bytes by **92.37%** (not necessarily model-context tokens). A known-pattern rules baseline repaired all six **known** mutations; that baseline is a pipeline sanity check, not an unseen-design comparison.

**Three LLM failures were preserved:** `fifo_full_drop`, `fifo_overflow`, and `arbiter_priority_flip`. The final v5 result matched the earlier 50% repair rate. These figures were transcribed from a local benchmark run; raw artifacts are not included in the source archive. This is a nine-case demonstration, **not** production qualification or a generalization claim. See [recorded experimental results](results/README.md) and the [evaluation protocol](docs/EVALUATION.md).

## The problem

An LLM says it found a hardware bug. Can you trust it? Traditional demos stop at the generated patch. VeriTrust continues: it executes a separately authored reference-model scoreboard, records the complete simulator trace, verifies the patch against the *same immutable test vectors*, and blocks exports until a human has reviewed an evidence package.

The core experiment has **nine small, versioned RTL fixtures**: three clean controls and six single-fault mutations across a four-entry FIFO, a two-request priority arbiter, and an eight-bit counter. Each includes directed edge cases and seeded randomized vectors. 

### Architecture

```mermaid
flowchart TD
  A[Behavioral contract + RTL fixture] --> B[Task-scoped tool discovery]
  B --> C[Specification sentence retrieval + source-aware memory]
  C --> D[Independent RTL simulator: iverilog + vvp]
  D --> E{Reference scoreboard passes?}
  E -->|Yes| G[Record clean/control result]
  E -->|No| F[Compact raw trace; preserve evidence hash]
  F --> H[Repair proposal: mutation-rule baseline OR local Ollama]
  H --> I[Minimal unique-substring patch policy]
  I --> J[Compile and simulate patched RTL in isolated working dir]
  J --> K{All oracle assertions pass?}
  K -->|No| L[Unresolved / failure report]
  K -->|Yes| M[Diff + counterexample + provenance package]
  M --> N{Human approval with rationale}
  N -->|Reject| O[Audit record; no export]
  N -->|Approve| P[Export verified artifact + manifest]
  D -. Raw logs .-> Q[Retained raw evidence]
  J -. Raw logs .-> Q
```

**A language model never judges its own success.** The oracle is independent Python logic compiled into a Verilog testbench, not a test script supplied by the repairing agent.

## 5-minute start

### 1. Install prerequisites

Python 3.10+ and Icarus Verilog (`iverilog` and `vvp`) are required for *real hardware evaluation*. Install with:

```bash
# macOS with Homebrew
brew install icarus-verilog

# Ubuntu / Debian
sudo apt-get update && sudo apt-get install -y iverilog
```

Windows: use WSL2 with the Ubuntu instructions or build the Docker image.

### 2. Install this repository

```bash
git clone https://github.com/mgorripa/veritrust-ai
cd veritrust-ai
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e '.[dev]'
veritrust doctor
```

### 3. Run your first real demonstration

```bash
veritrust cases
veritrust demo --case fifo_full_drop --agent rules
```

The command generates a testbench with 110 directed/randomized transactions, executes the baseline, finds an assertion failure, proposes a bounded patch via a **deterministic known-mutation-rule backend**, runs the patched source against the same testbench, and writes all evidence into `.veritrust/runs/<id>/`. A successful repair is marked `REPAIR_VERIFIED`, **not** automatically approved.

To approve and export:

```bash
veritrust runs
veritrust show <RUN_ID>
veritrust review <RUN_ID> --approve --reason "Checked the full-boundary counterexample and passing regression"
veritrust export <RUN_ID>
```

To demonstrate a rejection instead, use `--reject` with a clear rationale. Decisions are immutable for a given run: rerun the case if you want a new candidate.

### 4. Generate a real benchmark report

```bash
veritrust benchmark --agent rules --repeats 3 --output .veritrust/benchmark.json
```

The command produces `.veritrust/benchmark.json` and `.veritrust/benchmark.md` with observed scores and per-case links via run IDs. It **will refuse to invent scores** if the external simulator is unavailable. The `rules` backend intentionally recognizes known mutation patterns; treat its scores as a fixture sanity check, **not evidence of LLM generalization**.

### 5. Explore the human review dashboard

```bash
python -m pip install -e '.[ui]'
streamlit run src/veritrust/dashboard.py
```

See the trace, compacted error, source-backed contract evidence, patch diff, independent verdict, approval rationale and basic approval-fatigue indicator.

## Optional: model-driven repairs using a *free local* LLM

[Ollama](https://ollama.com/) provides a local model API. Install Ollama separately and pull a model that fits your RAM. Example:

```bash
ollama pull qwen2.5-coder:3b
veritrust demo --case arbiter_priority_flip --agent ollama --model qwen2.5-coder:3b --max-attempts 3
```

The model receives bounded failure feedback over at most three attempts in this example and returns a strict structured replacement (`old`, `new`, `explanation`). The system checks that `old` appears *exactly once*, applies only that edit, and reruns the independent simulator. **Local-model repairs may fail; unsuccessful proposals remain visible as real failures.** The exact model is configurable. The default is a small model for accessibility, not a claim of best accuracy.

To exercise actual LangGraph orchestration rather than the equivalent sequential pipeline:

```bash
python -m pip install -e '.[agents]'
veritrust demo --case counter_clear_priority --agent ollama --graph
```

LangGraph's conditional branches skip patch generation when the baseline already passes. The non-graph path intentionally uses the same logic so the project runs without installing framework dependencies.

## Optional MCP integration

```bash
python -m pip install -e '.[mcp]'
python -m veritrust.mcp_server
```

The MCP stdio server exposes `list_benchmark_cases`, `retrieve_specification`, `summarize_simulator_log`, `verify_fixture`, and `read_verification_report`. These are **safe read/staged operations**; there is deliberately no automatic approval/export tool. Configure an MCP-capable client to launch `python -m veritrust.mcp_server`. The default CLI invokes equivalent Python operations directly; it does **not** pretend that this direct call went over MCP.

## Optional local HTTP API

```bash
python -m pip install -e '.[api]'
uvicorn veritrust.api:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` for interactive API documentation. This API is a **local prototype without authentication**. Do **not** expose it publicly or give untrusted users access to it.

## Alternative: Docker

```bash
docker build -t veritrust .
docker run --rm --network none veritrust cases
docker run --rm --network none veritrust demo --case fifo_full_drop
```

Note: `docker run` without a volume does not retain run artifacts. `docker compose run --build veritrust` mounts `.veritrust/` for a benchmark. The Docker configuration disables networking and limits privileges, but is **not a security guarantee against malicious HDL**.

## Design details

| Layer | Implementation | What is actually proven |
|---|---|---|
| HDL scoreboard | Python oracle → generated testbench → Icarus `vvp` | Verifies tested behavior for supplied vectors |
| Test corpus | FIFO, arbiter, counter; 6 mutants + 3 clean | Directed fault detection and false-positive checks |
| Repair policies | Exact unique hunk, size cap, restricted HDL tasks | Reduces accidental/unapproved edits (not full isolation) |
| Baseline agent | Deterministic known-mutation rules | Pipeline smoke test, not novel general reasoning |
| Model agent | Local Ollama JSON replacement | Measures real model success/failure on the same scoreboard |
| Agent orchestration | Optional LangGraph state transitions | Reproducible conditional verification workflow |
| Tool discovery | Pinned essentials + task-scoped selection | No broad high-risk tool exposure |
| Programmatic outputs | Log filtering, hashing, retained raw log | Measurable text reduction; not billed token count |
| Retrieval | Sentence-level specification highlighter | Auditable source offsets, no paid vector DB |
| Memory | SQLite source hashes, volatility, TTL, audit | Recall-time verification, explicit forgetting reasons |
| Human review | Evidence + reason + immutable decision | No export before verified candidate + explicit approval |
| Evaluation | Repeated runs, controlled negative cases | Detection recall, false positives, verified repair rate |

**Limitations worth understanding:** This MVP does **not** claim formal equivalence, industrial EDA coverage closure, real-world generalization, remote multi-user security, or verified sandbox safety for arbitrary malicious HDL. The scoreboard proves the tested vectors only; the `rules` baseline is deliberately narrow. The project is small enough to understand end-to-end and extend with more realistic scenarios.

## Repo map

```text
src/veritrust/
  fixtures/         # read-only Verilog designs, mutations, contracts and manifest
  vectors.py        # independent FIFO/arbiter/counter oracle and deterministic stimulus
  simulator.py      # emitted testbenches, Icarus compiler, vvp result extraction
  patches.py        # minimal diff policy and known-pattern deterministic baseline
  ollama.py         # optional local language-model repair client
  diagnostics.py    # bounded oracle-assisted diagnostics for supported FIFO failures
  runner.py         # bounded iterative repair, permission-checked tool selection, traces + LangGraph
  router.py         # task-scoped tool discovery with risk labels
  retrieval.py      # source sentence selection + bounded programmatic log reduction
  memory.py         # source-verified TTL memory, contradictions, audit events
  workspace.py      # immutable human decision and approval-gated exports
  benchmark.py      # reproducible aggregate evaluation + markdown report
  dashboard.py      # review workbench (optional Streamlit)
  mcp_server.py     # stdio MCP tools (optional FastMCP)
  api.py            # local-only review API (optional FastAPI)
tests/              # policy, oracle, memory, integration and smoke tests
docs/               # design rationale, threat model, evaluation protocol
.github/workflows/ # simulator-backed CI plus measured artifacts
```

## Tests

```bash
pytest -q
```

Host-agnostic unit tests execute with Python alone; `tests/test_simulation_integration.py` runs real Icarus simulations when installed. GitHub Actions installs Icarus so the full integration suite and benchmark are expected to run on each push.

## Research questions to extend

1. **Ablation:** Compare model accuracy with raw simulator logs vs. programmatic summaries at a fixed model and deterministic seed.
2. **Generalization:** Introduce *held-out RTL* designs and unknown bug types, not just the six built-in mutations.
3. **Qualification:** Introduce evidence calibration, multi-seed stability, regression gates and tests that intentionally attack tool outputs.
4. **More formal reasoning:** Add SymbiYosys properties to catch defects not reached by a finite directed/random test set.
5. **Oversight:** Investigate whether evidence-rich review reduces false approvals compared with approve-only UX.

See [evaluation protocol](docs/EVALUATION.md), [architecture decisions](docs/ARCHITECTURE.md), [threat model](docs/THREAT_MODEL.md), and [development notes](docs/DEVELOPMENT.md).

## License

MIT. See `LICENSE`. No proprietary EDA IP or vendor data is included.


## Oracle-assisted FIFO causal diagnosis (v5)

For the built-in FIFO family, failed runs record a bounded, independently
computed acceptance-gate trace derived from the last passing occupancy and the
first failing vector. See [v5 design notes](docs/FIFO_CAUSAL_DIAGNOSTICS_V5.md).
This feature is **oracle-assisted**, not evidence of unaided LLM reasoning.
