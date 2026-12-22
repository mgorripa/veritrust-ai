# Contributing

Open an issue describing the failing invariant, reproduction steps and evidence. Keep new test fixtures deterministic. Changes to `vectors.py` are evaluator changes and must be reviewed independently from agent repair changes. Pull requests should include tests, a clear threat-model note if introducing a new tool, and measured results from real simulation when relevant.

Development: `python -m pip install -e '.[dev]'` then `pytest -q`. Keep model-provider calls optional; tests and basic CI must not require API keys.
