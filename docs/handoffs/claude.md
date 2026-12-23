# Claude handoff

- State: evaluation v2 scored once on 200 held-out worlds per family. Conditions 1 to 4 pass, 5 (silent drift) fails. See `docs/RESULTS.md`.
- Files: `benchmarks/`, `tests/eval/`, `docs/EVALUATION.md`, `docs/RESULTS.md`.
- Verification: `python3 -m unittest`; `python3 -m benchmarks.run --worlds 40` reproduces `benchmarks/results/dev.json` (about 3 minutes).
- Note: one agent worked both lanes at the owner's request. Code was frozen before each seed was drawn. Both seeds are spent.
- Open: history scaling with distractors, a dense baseline, and a fixture written by someone else.
- Next: extract real episodes from a repository's CI and commit history, then check whether conditions like these exist there.
