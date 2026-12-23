# Codex handoff

- State: `atlas/` has contract v2: five recall states, learned conditions, silent-change detection, and leads to verify. `memory.py` is unchanged as the exact-key control.
- Files: `atlas/contract.py`, `atlas/engine.py`, `atlas/rules.py`, `tests/unit/`.
- Verification: `python3 -m unittest` covers restart, conflicts, denied recall, overrides, leads, change and long histories.
- Open: change detection hurts rare exceptions. After a change it declines more than recent-first voting.
- Open: rules outside the vocabulary get confident wrong answers. Two fixes were tried and rejected.
- Open: recall refits a topic on every call, about 1 s at 1,600 episodes. Any cache must be kept per permission set.
- Next: cache fitted rules per topic and grants, with identical answers as the test. Tune on development only.
