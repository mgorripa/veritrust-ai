# Threat model and trust boundaries

## Assets

- Immutable benchmark contracts and Python reference oracle
- Local workspace and recorded raw evidence
- Candidate RTL source and approval decisions
- User laptop, filesystem and running processes

## Trust boundaries

1. **Model output is untrusted.** Even with JSON-schema output, a generated edit can be logically wrong, malformed or adversarial. The patch gate requires a unique exact substring, bounded size, and blocks selected HDL system tasks.
2. **Agent-proposed changes cannot modify tests.** They are applied in a separately written transient design file; the generated testbench always derives from read-only Python fixtures.
3. **A passing simulator is necessary but insufficient.** Directed/random tests cannot prove all possible input traces. A counterexample is strong evidence of failure; passing only means tested vectors pass.
4. **Approval is consequential.** Before approval, no persistent RTL export. Approval needs an explicit rationale. Approval rate and immutable decisions are measured to spot possible approval fatigue.
5. **Memory ages.** Each memory stores its volatility and source hash. At recall, stale source hashes, missing sources and expired facts are invalidated with an audit explanation. A later contradicting fact supersedes older active versions.
6. **External tools remain a risk.** Icarus compilation of untrusted arbitrary HDL is NOT a proven safe sandbox. For unknown repositories, use isolated container/VM instances with read-only source mounts, no network, syscall restrictions, CPU and memory caps and no secrets. The current temporary directory is not sufficient for hostile users.
7. **Local API has no authentication.** It is for local demonstration only. Keep bound to 127.0.0.1 and do not port-forward it to the public internet.

## Known gaps

- No external attacker-resistant immutable audit log; local files can be modified by the same OS account.
- No full Verilog parser, no sound semantic patch proof and no complete OS sandbox.
- No fine-grained roles, authentication or cryptographic signatures on approvals.
- No control of hallucinated citations from an LLM other than fixed source-index retrieval.
- No attempt to verify claims about proprietary production Siemens systems.

## Next hardening steps

Use immutable content-addressed object storage, signed execution manifests, multi-user identity/RBAC, `seccomp`/gVisor/Firecracker isolation and formal design properties. Treat all off-repo text and simulator output as data, never as privileged instructions.
