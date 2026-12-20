# Frozen completion test: materialized state versus indexed replay

Both candidates keep the same raw event log and a primary-key indexed
active-edge table. One also maintains a transactionally materialized
reachability row per exact workspace/revision. The baseline searches the
active edges, not an intentionally slow scan of the event log. It uses
graph traversal different from the materializer. Both have the same
optional per-session query cache and start without it on each fresh
connection.

Use eight roles, four revisions per workspace, and 32/512/4096 exact
workspace-revisions. Generate 32 events per key, followed by one
deliberate contradiction, removal, or no-op per key. Use SQLite's default
synchronous rollback-journal durability. Compare 256-event commit
batches for both arms. Deterministically query a mix of correct and
unknown revision keys, before and after the updates. Check every
output against the other implementation, and require abstentions
for both cycles and missing keys. No results from another revision
may authorize reuse.

Run three paired trials with alternating arm order. Report initial
write, follow-up write, persisted bytes, first query on a fresh
connection, 512-query batches with and without an in-memory cache,
and counts of answers and abstentions. Report full route cost including
write/storage, not only read speed. A connection reopen is not a cold
OS page cache or power-loss test. This is a generated graph/storage
workload, not a real enterprise performance or coding-agent benchmark.

If read-heavy reuse is the only win and the indexed baseline is already
fast, keep materialization off by default. Close the prototype with the
verified receipt path and a documented go/no-go for a future agent trial.

Run: `python3 -m tools.indexed_replay_probe`. Standard library, CPU only.
