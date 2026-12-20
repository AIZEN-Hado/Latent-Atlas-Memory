# On pinned Rich code, history did not earn a place in check routing

The [frozen pilot](REAL_CHECK_ROUTING_PROTOCOL.md) used the real
[Rich theme parser](https://github.com/Textualize/rich/tree/43d3b04725ab9731727fb1126e35980c62f32377)
on 16 controlled config cases, grouped by four edit mechanisms. Twelve
cases contained a regression. For every held-out group, outcome history
selected **expanded-token inspection**, which the corresponding
fresh-only policy already used. The two policies made identical check
decisions. History fitting took 42.87, 162.97, 42.87 ms
across four folds in each of three processes; that cost is reported
separately from dispatch below.

| Policy | First check hit | Incident detected with fallback | Actual checks with fallback | Suite dispatch ms, median [range] |
| --- | ---: | ---: | ---: | ---: |
| direct | 8/12 | 12/12 | 24 | 3.40 [3.30, 4.69] |
| selector | 10/12 | 12/12 | 22 | 3.17 [2.61, 4.37] |
| raw | 8/12 | 12/12 | 24 | 7.28 [7.22, 9.21] |
| expanded | 12/12 | 12/12 | 20 | 7.39 [7.13, 10.07] |
| history | 12/12 | 12/12 | 20 | 7.58 [6.90, 8.31] |
| all-direct | 8/12 | 12/12 | 32 | 4.70 [4.68, 4.72] |

With one check, the expanded inspection found 12/12 incidents versus
8/12 for fixed order. With a fallback, fixed order found 12/12 and its
median dispatch time was less than half the history arm's. The inspection
saved four final checks but duplicated much of Rich's parsing work. The
global candidate rule was too weak to justify training here: it has no
current signal for when to change controls, and it picked the same control
in every fold.

This measures time to detect at least one regression, not comprehensive
verification. Except for all-direct, fallback stops after the first
observed failure. All-direct really checks both surfaces and its
first-hit column is descriptive, not a one-check policy. Each dispatch
sample covers all 16 in-memory cases and excludes imports, acquisition,
fixture creation, and outcome grading. The table aggregates medians across
three process runs with seven rotated repetitions each. Outcome rows and
learned choices reproduced exactly. Timings vary; differences between
history and its identical fresh policy are noise, not a learned effect.

## Decision

Do not add learned control selection to the default runtime. Keep
exact receipts and real checks. Another theme-ranking variant is not a
good next investment. Use an independently held-out incident stream
where direct checks are materially expensive, and test a different claim:
can a version-scoped action→outcome state retain a verified dependency
from an earlier task that is missing from the current task, and improve
the next real action over fresh-only and retrieval at equal total cost?
Include local exceptions and ablate the numerical state separately from
the stored evidence. If the new state doesn't improve held-out decisions,
retire it rather than adding knobs.

`python3 -m tools.real_check_routing_probe` reproduces the pilot.
[Raw outcome rows](real_check_routing_results.json) and
[repeat timings](real_check_routing_timings.json). CPU only.
