# Claude handoff

- State: real-library audit passed its held-out gate (`docs/REAL_CODE.md`). The engine now uses footprints directly, and a numpy 1.26 to 2.1 upgrade recalls 12 of 13 tasks correctly.
- Files: `benchmarks/real/`, `benchmarks/results/real/`, `docs/REAL_CODE.md`, `docs/AGENT_TEST.md`.
- Verification: `python3 -m unittest`; `python3 -m benchmarks.real.upgrade_demo` (needs uv and PyPI).
- Note: at the owner's request, Claude also worked the engine lane while Codex was unavailable.
- Open: the agent test in `docs/AGENT_TEST.md` is designed but not run. It needs owner approval for model cost.
- State: no-model repair floor built (`atlas/repair.py`, `benchmarks/agent/floor.py`). Development: 26% of broken memories fixed. Fresh libraries: gate failed, only one library had enough breaks. See `docs/AGENT_TEST.md`.
- State: project-history memory test (`benchmarks/history/`, `docs/HISTORY.md`). Held out on 9 projects, all three gate conditions pass: +5.6 points on source files and +6.9 on tests over memory that skips missing files, and 2.45 times file-name search.
- Next: give the engine a file-and-test recall built on `benchmarks/history/recall.py`, then run the agent test if approved.
