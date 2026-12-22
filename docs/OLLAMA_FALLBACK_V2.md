# Ollama fallback v2: no-op proposals and functional repair

This patch responds to two observed local-model failures:

- Small coding models returned syntactically valid edits that did not address the failed arbiter priority rule.
- A larger model returned unchanged RTL three times because the exact `old`/`new` substring protocol is brittle.

## Changes

1. **Dual repair protocols:** attempt 1 requests a unique old/new hunk; later attempts request the complete corrected Verilog module. The second protocol is intended to reduce format friction for local models.
2. **Counterexample-first prompt:** reinforces that the model must reason about functional behavior under the supplied specification and failing inputs.
3. **Safety checks on full-module responses:** preserve module name, port declaration and a single `endmodule`; convert the response to a reviewable diff using the original file. This is *not* a security sandbox.
4. **Audit artifacts:** `attempt_N.proposal.json` is persisted for every parsed model proposal, including no-ops or rejected candidates.
5. **Independent verification remains mandatory:** no claim of success is accepted without simulator checks, and only verified candidates can enter human approval.

## Installing

Unzip `VeriTrust_Ollama_Fallback_v2.zip` into the folder that contains `veritrust-ai`.

On macOS if your working folder is `~/Downloads/veritrust-ai`:

```bash
cd ~/Downloads/veritrust-ai
cp src/veritrust/ollama.py src/veritrust/ollama.py.before-v2
cp src/veritrust/runner.py src/veritrust/runner.py.before-v2
unzip -o ~/Downloads/VeriTrust_Ollama_Fallback_v2.zip -d ~/Downloads
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest -q
veritrust demo --case arbiter_priority_flip --agent ollama --model qwen2.5-coder:7b --max-attempts 3
```

Inspect `REPAIR_VERIFIED`, `REPAIR_FAILED`, or `UNRESOLVED`. A model isn't guaranteed to succeed. Find structured proposals and simulator evidence under `.veritrust/runs/<run_id>/`.

## Limitations

- Full-module fallback is designed for small, single-module examples (up to 4 KiB); this is not a general SystemVerilog refactoring engine.
- HDL is untrusted executable input. For arbitrary third-party RTL, run the simulator in an OS-enforced sandbox/container without network access or elevated privileges.
- Regression tests here use a mocked model response. Actual Ollama models were **not** executed in the packaging environment. Simulator integration was not available here.
- If the larger model keeps returning unchanged logic, that is a model failure and should be captured as a benchmark limitation, not hidden with a hardcoded patch.
