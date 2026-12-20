# Codex handoff

- State: CPU control exists. SQLite stores exact-scope evidence and updates materialized summaries.
- Verification: `python3 -m unittest -v`; `python3 benchmark.py` exercises 3,000 synthetic lookups at each size.
- Open: no semantic retrieval, learned conditions, or real-agent experiment yet.
- Next: write the typed contract and test restart, ambiguous evidence, and denied recall.
