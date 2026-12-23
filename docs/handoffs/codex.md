# Codex handoff

- State: `atlas/footprint.py` (what a solution used, and what is gone) and `atlas/expiry.py` (risk of not working) are new and tested. The conditional recall engine is unchanged.
- Files: `atlas/`, `tests/unit/`. Branch `codex/memory-core` has a separate, earlier `atlas/` package. The two are not merged and share file names.
- Verification: `python3 -m unittest`.
- Open: footprints are not yet stored by `Atlas.record` or checked by `Atlas.recall`.
- Open: dated notices should rank re-runs only. They wrongly withheld 7% of working geopandas lessons.
- Next: store the footprint with each verified event, and return `stale` with the missing names when the current workspace lacks one.
