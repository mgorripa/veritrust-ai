# Known-pattern rules baseline — local recorded benchmark

**Observed 2026-12-22; values copied from the user's simulator-backed benchmark output.** Original run artifacts remain on the user's Mac and are not part of this repository archive.

```bash
veritrust benchmark --agent rules --repeats 1 --output .veritrust/rules_baseline.json
```

- Nine fixture trials (six defective, three clean)
- Detection recall: 6/6 (100%); false-positive rate: 0/3 (0%)
- Verified repair rate: **6/6 (100%)**
- Raw simulator bytes: 16,032; compact bytes: 1,224 (92.37% reduction)

**Interpretation:** This backend knows the built-in mutation patterns. It exists to sanity-check the qualification pipeline. Its 100% repair rate does **not** generalize to unseen RTL or show superiority over a local LLM. The log metric measures bytes, not billed tokens.
