# Indirect-regression routing on pinned Click

Mutate two ordinary formatting behaviors in Click 8.1.8: row padding directly,
and counting visible characters indirectly via the imported `term_len`
helper. The grader runs ordinary local behavior checks independently on each
temporary copy. Also check an equivalent parenthesis-only edit, an earlier
helper defect paired with a stale clean receipt, and two simultaneous defects.
The source and fixtures are public and benign; no upstream changes are made.

Compare fixed order, text-only direct scope, AST-normalized direct scope,
limited static dependency closure, the same dependency footprint declared by
hand, and broad-first. A simple static map only follows direct names and
explicit relative imports in these two modules, not arbitrary Python dispatch.
All use the same cost ceiling of three assigned units, not measured seconds.
Cheap diagnosis costs one and a targeted group costs two; broad costs three
when available. A tied or empty candidate set falls back to fixed priority.
Only use a scoped inference when a clean baseline receipt binds both source
files in the fixture. Integrity of the two-file comparison does not establish
full environment or test dependency provenance.

Run `python3 -m tools.click_dependency_diagnostic`. Both check groups are
actually executed independently to score each source state, then the arm
choices are replayed. Count affected groups found. Equal results with the
hand-declared footprint do not establish superiority or learned memory.
