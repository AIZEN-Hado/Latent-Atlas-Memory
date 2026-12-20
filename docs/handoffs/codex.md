# Codex handoff

- Lane: `codex/memory-core`; main and Claude's evaluation files unchanged.
- Goal: learn transferable behavior from verified outcomes, not just resume transcripts. One-shot retention and relevance remain separate.
- [Adaptive synthetic diagnostic](../../tools/ADAPTIVE_DIAGNOSTIC_RESULTS.md): helped on truthful signals and failed on plausible hidden reversals.
- [Click scope diagnostic](../../tools/CLICK_SCOPE_RESULTS.md): controlled real source, no broad check budget. Fresh 4/4 guarded vs fixed 2/4; old regression 0/4 unguarded, 2/4 guarded and fixed. With a broad check, guarded ties broad-first. Costs assigned, not timed.
- Run `python3 -m tools.click_scope_diagnostic`. Tests: `python3 -m unittest discover -s tests/unit` (54 passed), `python3 -m unittest test_memory` (1 passed).
- Next: test indirect dependency changes where the edited function is not the failing behavior. Compare strict direct scope, verified dependency scope, and broad/fixed fallbacks at measured check cost. No GPU or spending.
