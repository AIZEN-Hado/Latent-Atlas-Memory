# Codex handoff

- Lane: `codex/memory-core`; main and independent evaluation lane unchanged.
- [Scoped retry](../../tools/SCOPED_RETRY_RESULTS.md): `atlas/rejections.py` vetoes only an exact expression already verified to fail on the same inputs. Click scripted control still solved 2/2; the Qwen Coder 0.5B probe went from two bad executions to zero, but solved 0/2 either way.
- [Archive pressure](../../tools/ARCHIVE_PRESSURE_RESULTS.md): `atlas/store.py` uses indexed scope stepping with a covering scan fallback. At 100k synthetic episodes in one distractor scope a revoked miss fell from 44.76 ms to 0.030 ms; 10k scopes still stressed the fallback. The old exact record stayed 41 characters.
- Commands: `python3 -m unittest discover -s tests/unit` (32 passed), `python3 -m unittest test_memory` (1 passed), `python3 -m tools.click_retry_probe`, `python3 -m tools.probe_archive_pressure`.
- Keep learned advice and rejected candidates separate from verified evidence. Do not claim model repair improvement, generalization, or unbounded context.
- Next: recruit additional benign pinned repo tasks and add an honest positive control using the same model and output budget. Only score memory lift when the model can solve at least some cases; compare strongest history baselines at fixed budgets. No paid runs.
