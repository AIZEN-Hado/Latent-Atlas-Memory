# Cross-repository repair pilot

This extends the controlled Click [repair pilot](CLICK_RESTART_PILOT.md) to
two independently owned Python projects. No upstream files were changed.

| Repository pin | Controlled repair | Grader checks |
| --- | --- | ---: |
| [Rich 13.9.4](https://github.com/Textualize/rich/tree/43d3b04725ab9731727fb1126e35980c62f32377) | Raise the minimum rendering width without dropping a larger bound | 3 |
| [attrs 25.1.0](https://github.com/python-attrs/attrs/tree/fbff14eeaf817e4b34e9c5727c8d546dc118a346) | Restore inclusion by exact type, name, or attribute | 5 |

Each grader passes on the pinned upstream source and the known correct
expression, and detects the injected regression. A previously attempted
alternative was run on its own checkout and failed a visible case. Only its
expression and observed mismatch enter the note. The evidence store closes
and reopens before the second session. The scoring tests and correct patch
never enter either scored prompt.

The two scored arms use the same model, task text, source snippet, token cap,
and one attempt per task; one gets no memory and the other gets one exact,
verified prior-failure note. A third, unscored arm directly supplies the
correct expression. Its only purpose is to check that the model and bounded
patch interface can carry a known-valid expression through to the grader.
It is not an oracle score counted toward memory benefit.

## Observed results

| Arm | Repairs passed | Invalid expressions | Patch evaluation errors |
| --- | ---: | ---: | ---: |
| No memory | 0/2 | 1 | 1 |
| Verified failed-attempt note | 0/2 | 2 | 0 |
| Answer supplied (unscored control) | 2/2 | 0 | 0 |

Neither repair succeeded without the answer. Both positive controls passed
all applicable checks when the correct expression was in the request, so the
adapter can handle the expected answer. The scored memory arm produced no
accepted candidate; it did not repeat the exact prior failure. We therefore
cannot tell whether the same notes would improve a model that can solve
some of these tasks. The next model needs a pre-registered capability gate
on separate development repairs without answer hints before more scored runs.

This is a two-task diagnostic: the repository sources are real, the defects
and grader cases are controlled, and the model proposes one expression, not
an autonomous coding sequence. The test is not a sealed corpus and upstream
code might have been present in the model's training data. A failure to raise
pass rate is not evidence that all models or memory approaches fail.

## Reproduce

```sh
python3 -m tools.cross_repo_restart_pilot
# After starting the local CPU server from RESTART_SMOKE_RESULTS.md:
python3 -m tools.cross_repo_restart_pilot --model atlas-qwen-coder-0.5b
```

The model was the pinned Qwen2.5-Coder 0.5B Q4_K_M from the earlier
[CPU smoke run](RESTART_SMOKE_RESULTS.md), seed 73 and temperature zero.
No GPU, account, or paid service was used.
