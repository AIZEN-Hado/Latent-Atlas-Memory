# Current work

Read only your lane before resuming.

## Codex handoff

- State: CPU control exists. SQLite stores exact-scope evidence and updates materialized summaries.
- Verification: `python3 -m unittest -v`; `python3 benchmark.py` exercises 3,000 synthetic lookups at each size.
- Open: no semantic retrieval, learned conditions, or real-agent experiment yet.
- Next: write the typed contract and test restart, ambiguous evidence, and denied recall.

## Claude handoff

- State: evaluation lane ready to pick up; no Claude run has been recorded.
- Open: fixture generation, independent baselines, and a sealed held-out task split.
- Next: write an episode fixture and scoring contract without implementing the engine. Include unknown conditions and a verified local override.
