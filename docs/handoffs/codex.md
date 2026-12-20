# Codex handoff

- Lane: `codex/memory-core`; main and Claude's evaluation files unchanged.
- Goal: learn transferable behavioral consequences from verified experience with one-shot evidence capture. A reliable check selector is a milestone, not the final claim.
- [Adaptive diagnostic](../../tools/ADAPTIVE_DIAGNOSTIC_RESULTS.md) showed both help from accurate signals and harm from misleading signals.
- [Click dependency probe](../../tools/CLICK_DEPENDENCY_RESULTS.md): indirect helper scenarios 4/4 for static dependency scope and hand-declared scope versus 2/4 for direct AST scope. Tied broad-first when affordable. Costs assigned, controlled real-source defects, no learned advantage.
- Run `python3 -m tools.click_dependency_diagnostic`. Tests: `python3 -m unittest discover -s tests/unit` (57 passed); `python3 -m unittest test_memory` (1 passed).
- Next: record observed check dependencies, including runtime inputs missed by static analysis; test on another pinned benign source project and time the real checks. Keep broad fallback, no paid compute.
