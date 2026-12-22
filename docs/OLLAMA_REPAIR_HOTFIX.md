# Ollama repair feedback hotfix (2026-12-22)

## Symptom
A small coding model sometimes proposes a cosmetic Verilog change and then returns empty replacement fields on subsequent retries, leaving the run `UNRESOLVED`. This is **a failed LLM repair**, not a failed simulator or Ollama installation.

## Changes
- `src/veritrust/ollama.py`: sends the full short verification contract, asks for a semantic repair rather than cosmetic edits, and sets JSON-schema minimum lengths for replacement fields.
- `src/veritrust/runner.py`: includes failing stimulus inputs and reference-model expected outputs in the repair prompt, preserves useful simulator feedback for bounded retries. The independent oracle and approval gate remain unchanged.
- `tests/test_ollama_prompt.py`: tests prompt contracts, scoreboard feedback and the model adapter using mocked responses. These tests do **not** establish real LLM repair accuracy.

## After copying files into the original project

```bash
cd ~/Downloads/veritrust-ai
source .venv/bin/activate
python -m pytest -q
veritrust demo --case arbiter_priority_flip --agent ollama --model qwen2.5-coder:3b --max-attempts 3
```

If the small model continues to fail, optionally test `qwen2.5-coder:7b` after checking memory and download constraints. Do not silently fall back to a known-mutation rules patch when evaluating the LLM.
