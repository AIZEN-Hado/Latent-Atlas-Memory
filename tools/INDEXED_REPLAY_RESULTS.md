# Indexed replay is the better default

The [frozen replay benchmark](INDEXED_REPLAY_PROTOCOL.md) compared two
SQLite layouts with identical archives and indexed exact-scope live edges.
The compiled layout additionally materializes relation state on write.
Every before/after query agreed with an independently stated expected
outcome. In the largest updated workload, both answered 184 requests
and abstained on 328 per trial. This is parity for the synthetic graph,
not a measure of what an agent learned.

| Workspace-revisions | Policy | Initial write ms | Update batch ms | First query ms | 512 queries ms | Same, session cache ms | Database bytes |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 32 | compiled | 8.15 | 1.10 | 0.21 | 10.25 | 1.43 | 32,768 |
| 32 | indexed | 6.67 | 1.22 | 0.60 | 16.65 | 1.61 | 28,672 |
| 512 | compiled | 125.64 | 21.72 | 0.32 | 8.45 | 3.16 | 290,816 |
| 512 | indexed | 68.51 | 2.44 | 0.15 | 12.00 | 4.10 | 278,528 |
| 4096 | compiled | 946.95 | 133.13 | 0.25 | 12.04 | 2.78 | 2,387,968 |
| 4096 | indexed | 874.77 | 33.42 | 0.26 | 35.65 | 6.18 | 2,314,240 |

Entries are medians of three paired runs. On 131,072 initial events, the
compiled option saved 3.40 ms per cached batch but cost about 100 ms extra
for the update batch and 72 ms extra to build. At those point estimates,
the update cost alone takes roughly 30 additional 512-query batches to
recover. That is a workload illustration, not a universal threshold.
Single-query timing is close on the largest workload. The reopens reset
the connection/session cache; they do not flush the operating system's
page cache. There is no full-agent latency or power-loss claim.

**Decision:** keep indexed replay as the reference default and leave
materialization opt-in for research. No evidence supports turning a
heuristic into receipt authority. No runtime default was changed by
this benchmark. See [raw timings and counts](indexed_replay_results.json).
