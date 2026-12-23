# Current work

Read only your lane before resuming.

## Codex handoff

- State: `atlas/footprint.py` (what a solution used, and what is gone) and `atlas/expiry.py` (risk of not working) are new and tested. The conditional recall engine is unchanged.
- Files: `atlas/`, `tests/unit/`. Branch `codex/memory-core` has a separate, earlier `atlas/` package. The two are not merged and share file names.
- Verification: `python3 -m unittest`.
- Open: footprints are not yet stored by `Atlas.record` or checked by `Atlas.recall`.
- Open: dated notices should rank re-runs only. They wrongly withheld 7% of working geopandas lessons.
- Next: store the footprint with each verified event, and return `stale` with the missing names when the current workspace lacks one.

## Claude handoff

- State: real-library audit scored once on 12 held-out libraries. All three gate conditions pass. See `docs/REAL_CODE.md`. The synthetic stage 1 results are in `docs/RESULTS.md`.
- Files: `benchmarks/real/`, `benchmarks/results/real/`, `docs/REAL_CODE.md`.
- Verification: `python3 -m unittest`; `sha256sum -c benchmarks/real/FROZEN.sha256` covers the protocol section as it was frozen, so `docs/REAL_CODE.md` and later scripts now differ.
- Note: held-out libraries are spent. New tuning needs new libraries.
- Open: real agent memories in place of documentation examples, and detection of changed results.
- Next: give one fixed, capable agent the same tasks with plain memory and with footprint-checked memory after a library upgrade. Count tasks passed and stale actions. Needs owner approval for model cost.
