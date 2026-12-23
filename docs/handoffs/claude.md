# Claude handoff

- State: real-library audit scored once on 12 held-out libraries. All three gate conditions pass. See `docs/REAL_CODE.md`. The synthetic stage 1 results are in `docs/RESULTS.md`.
- Files: `benchmarks/real/`, `benchmarks/results/real/`, `docs/REAL_CODE.md`.
- Verification: `python3 -m unittest`; `sha256sum -c benchmarks/real/FROZEN.sha256` covers the protocol section as it was frozen, so `docs/REAL_CODE.md` and later scripts now differ.
- Note: held-out libraries are spent. New tuning needs new libraries.
- Open: real agent memories in place of documentation examples, and detection of changed results.
- Next: give one fixed, capable agent the same tasks with plain memory and with footprint-checked memory after a library upgrade. Count tasks passed and stale actions. Needs owner approval for model cost.
