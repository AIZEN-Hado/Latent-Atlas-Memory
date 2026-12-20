# Archive pressure: missing lookups can be harder than exact recall

A generated SQLite archive holds one old verified observation and 1,000 to
100,000 later distractors under the same workspace and topic. The tested
queries retrieve the old exact record, search for a nonexistent revision when
some other record is readable (`stale`), and repeat the miss after access is
revoked (`unknown`, with no content). The exact query returns the same 41
characters throughout. Fresh connections reopen the same files; this is not an
OS cache flush. The records are synthetic, not company data.

The old stale check scanned the other versions to enumerate distinct access
scopes. The new index can jump between scopes, checking access before looking
for older inputs in that scope. After 32 distinct scopes it switches to a single
covering range scan for the rest. The threshold is a pragmatic choice from the
stress test, not a tuned universal optimum. Creating the index incurs a
one-time migration and extra storage.

## Observed CPU medians, 31 calls per case

| Archive shape at 100,000 distractors | Exact, warm | Unknown after revocation | DB size |
| --- | ---: | ---: | ---: |
| Old path, one distractor scope | 13.4 µs | 44.76 ms | 35.67 MB |
| Indexed hybrid, one distractor scope | 13.3 µs | 0.030 ms | 42.84 MB |
| Indexed hybrid, 10,000 distractor scopes | 23.7 µs | 42.72 ms | 45.46 MB |

The fresh-connection exact median was about 0.28 ms for the one-scope indexed
case, including connection open. The one-scope gain cost about 20% more database
space. Many scopes still made missing lookups expensive, although the hybrid
was faster than using one SQL query per scope throughout (188.23 ms in the
same stress shape). These are two sequential local runs plus a stress probe,
not an SLA or evidence of timing-side-channel resistance. The algorithm does
not assume a grant set, and results continue to distinguish access from
historical presence only where access permits.

```sh
python3 -m tools.probe_archive_pressure
python3 -m tools.probe_archive_pressure --sizes 100000 --scopes 10000
```

These measurements establish bounded output and an indexed exact lookup over
this fixture, not retrieval quality as text history grows. The next pressure
case should give the same agent a useful old experience plus distractors and
compare successful recovery at the same token budget.
