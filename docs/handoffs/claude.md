# Claude handoff

- State: real-library audit passed its held-out gate (`docs/REAL_CODE.md`). The engine now uses footprints directly, and a numpy 1.26 to 2.1 upgrade recalls 12 of 13 tasks correctly.
- Files: `benchmarks/real/`, `benchmarks/results/real/`, `docs/REAL_CODE.md`, `docs/AGENT_TEST.md`.
- Verification: `python3 -m unittest`; `python3 -m benchmarks.real.upgrade_demo` (needs uv and PyPI).
- Note: at the owner's request, Claude also worked the engine lane while Codex was unavailable.
- Open: the agent test in `docs/AGENT_TEST.md` is designed but not run. It needs owner approval for model cost.
- Next: pick fresh libraries, record the outputs of their examples, then run the agent test.
