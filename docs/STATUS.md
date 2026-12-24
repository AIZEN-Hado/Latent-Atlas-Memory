# Current work

Read only your lane before resuming.

## Codex handoff

- State: contract v3. `Atlas.record` stores each event's footprint and notices. `Atlas.recall` sets aside successes whose footprint fails in the current process. It then returns another working action, or `stale` with `missing` names and the library's `hints`. Version 2 journals are upgraded in place.
- Files: `atlas/contract.py`, `atlas/engine.py`, `atlas/footprint.py`, `tests/unit/test_footprint_recall.py`.
- Verification: `python3 -m unittest` (36 tests). Synthetic results in `benchmarks/results/dev.json` are unchanged.
- Open: behavior changes (same names, different results) are invisible to footprints.
- Open: branch `codex/memory-core` has its own `atlas/` package and is not merged with this one.
- Next: reconcile the two `atlas/` packages before either branch reaches main.

## Claude handoff

- State: real-library audit passed its held-out gate (`docs/REAL_CODE.md`). The engine now uses footprints directly, and a numpy 1.26 to 2.1 upgrade recalls 12 of 13 tasks correctly.
- Files: `benchmarks/real/`, `benchmarks/results/real/`, `docs/REAL_CODE.md`, `docs/AGENT_TEST.md`.
- Verification: `python3 -m unittest`; `python3 -m benchmarks.real.upgrade_demo` (needs uv and PyPI).
- Note: at the owner's request, Claude also worked the engine lane while Codex was unavailable.
- Open: the agent test in `docs/AGENT_TEST.md` is designed but not run. It needs owner approval for model cost.
- State: no-model repair floor built (`atlas/repair.py`, `benchmarks/agent/floor.py`). Development: 26% of broken memories fixed. Fresh libraries: gate failed, only one library had enough breaks. See `docs/AGENT_TEST.md`.
- State: project-history memory test (`benchmarks/history/`, `docs/HISTORY.md`). Held out on 9 projects, all three gate conditions pass: +5.6 points on source files and +6.9 on tests over memory that skips missing files, and 2.45 times file-name search.
- State: learning memory v2 (`atlas/locate.py`, `docs/HISTORY.md`). Held-out Python: all five conditions pass. Nine projects in Go, JavaScript, Rust, Java and Ruby: four pass, weight updates from use show no gain.
- Tool: `python3 -m atlas.where REPO "task"` works on any git repository.
- State: one joined memory (`atlas/session.py`, MCP server `atlas/server.py`, `docs/BRIEFING.md`). Ranking past tasks by predicted files passes its gate in all 18 projects.
- Owner declined the paid agent test for now. Do not run it without a new yes.
- Direction from the owner: a persistent multi-tier memory that removes the context limit, and nothing else.
- State: tiers (`atlas/tiers.py`), Claude Code hooks (`atlas/hook.py`), six MCP tools (`atlas/server.py`), `docs/TIERS.md`. Gate missed on one condition: sympy docstring recall 83, needed 85.
- Next: run it inside a real Claude Code session, then improve recall when the words differ.
- State: digest on arrival (`atlas/digest.py`, `atlas/shorten.py`, `docs/DIGEST.md`). Held out on 7 projects: five of six conditions pass, test names miss when more than 30 tests fail. The hook has run inside the real Claude Code with a stand-in API.
- Next: the same for files the agent reads, then a comparison with RTK, then `everythingClaudeMOD` (nothing pushed there; needs the owner's yes).
