# Current work

Read only your lane before resuming.

## Codex handoff

- State: `atlas/` has contract v2: five recall states, learned conditions, silent-change detection, and leads to verify. `memory.py` is unchanged as the exact-key control.
- Files: `atlas/contract.py`, `atlas/engine.py`, `atlas/rules.py`, `tests/unit/`.
- Verification: `python3 -m unittest` covers restart, conflicts, denied recall, overrides, leads, change and long histories.
- Open: change detection hurts rare exceptions. After a change it declines more than recent-first voting.
- Open: rules outside the vocabulary get confident wrong answers. Two fixes were tried and rejected.
- Open: recall refits a topic on every call, about 1 s at 1,600 episodes. Any cache must be kept per permission set.
- Next: cache fitted rules per topic and grants, with identical answers as the test. Tune on development only.

## Claude handoff

- State: evaluation v2 scored once on 200 held-out worlds per family. Conditions 1 to 4 pass, 5 (silent drift) fails. See `docs/RESULTS.md`.
- Files: `benchmarks/`, `tests/eval/`, `docs/EVALUATION.md`, `docs/RESULTS.md`.
- Verification: `python3 -m unittest`; `python3 -m benchmarks.run --worlds 40` reproduces `benchmarks/results/dev.json` (about 3 minutes).
- Note: one agent worked both lanes at the owner's request. Code was frozen before each seed was drawn. Both seeds are spent.
- Open: history scaling with distractors, a dense baseline, and a fixture written by someone else.
- Next: extract real episodes from a repository's CI and commit history, then check whether conditions like these exist there.
