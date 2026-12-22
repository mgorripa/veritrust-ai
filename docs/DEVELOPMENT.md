# Development log and reproducible milestones

## Goal

Prototype a small evidence-first EDA agent reliability platform, where the simulator rather than the LLM judges repair correctness. Keep the entire demonstration free to run, open source, testable and understandable by one engineer.

## Design choices you should be able to defend in an interview

**Why not start with a multi-agent swarm?** A single controlled planner–tool–repair–verifier workflow has fewer failure modes and makes ablations measurable. The graph interface permits adding specialized agents later without weakening the oracle boundary.

**Why literal patch hunks?** Single-hunk exact matches are deliberately restrictive. They are easy to audit and make it impossible to accidentally overwrite testbenches. A future patch parser can add multi-file diffs behind strict allowlists.

**Why not send raw tool output to a large LLM?** Full logs are retained locally and hashed. A compact programmatic summary is passed to the proposer. This helps reduce irrelevant context but the actual impact on accuracy must be measured rather than assumed.

**Why not a commercial RTL simulator?** Using Icarus keeps the project accessible and reproducible. Commercial simulator support can become a pluggable backend later.

**Why a transparent rules backend?** It supplies an inexpensive integration regression that should achieve the expected behavior on known injected faults. LLM accuracy is evaluated separately, not hidden behind hand-authored fixes.

## Extension tickets

- [ ] Add realistic FIFO depth parametrization and asynchronous reset variants.
- [ ] Add latency-sensitive UART and round-robin arbiter verification tasks.
- [ ] Add measured baseline-vs-compressed context ablation for the *same* model.
- [ ] Add a multi-seed held-out defect corpus with train/evaluation separation.
- [ ] Add bounded multi-try Ollama planning and correction from failing patches.
- [ ] Add formal assertions through open-source Yosys/SymbiYosys.
- [ ] Add source spans and multi-file diffs with a real Verilog parser.
- [ ] Add deployment on Kubernetes with per-run sandboxed simulator jobs.
- [ ] Add CI benchmark regression thresholds after a statistically meaningful baseline exists.

## Before sharing publicly

1. Install `iverilog`, run `pytest -q`, and generate a simulator-backed benchmark report.
2. Open the Streamlit dashboard, make one valid rejection and one justified approval, and verify the audit records.
3. Run Ollama and record its *actual* score; expect imperfect results on a small local model.
4. Replace `<YOUR-REPOSITORY-URL>` in README with the real GitHub link.
5. Add a short screen capture showing the failing trace, minimal patch, passing simulation and evidence-based review.
6. Write a short first-person project note about a design tradeoff and an experiment **you personally ran and understood**. Do not claim results that were never tested.
