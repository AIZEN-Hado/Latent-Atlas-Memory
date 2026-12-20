# Click restart pilot: a remembered failure can be copied

This pilot runs two small, deliberately introduced formatting regressions on
[Click 8.1.8](https://github.com/pallets/click/tree/934813e4d421071a1b3db3973c02fe2721359a6e).
The upstream project is unchanged. These are real source files with controlled
defects and visible repair instructions, not historical issues or a sealed
generalization benchmark. The model produces a single bounded Python
expression rather than running an interactive coding agent.

For each defect, we measured a plausible failed repair in a separate checkout,
stored the observed mismatch, and reopened the memory store. The note includes
the failed expression and the observed failure, not the correct expression.
Every model arm starts a fresh request with the same mutated function, budget,
and task. Lexical and exact-scope recall receive identical relevant evidence in
this sparse history; this checks whether the model uses the evidence, not
whether one retrieval method beats the other. Validation runs three behavioral
checks per repair. The upstream control passes all checks and each injected
mutation fails at least one. The trainer and the graders are not consulted
when composing repair expressions.

## First CPU run

| Memory arm | Passed tasks | Invalid patch responses | Repeated the recorded failed expression |
| --- | ---: | ---: | ---: |
| None | 0/2 | 2 | 0 |
| Flat lexical | 0/2 | 1 | 1 |
| Exact scope | 0/2 | 1 | 1 |

On the row-padding task, both memory arms copied the failed over-padding
expression, even though the note described why it failed. In the length task,
all arms supplied a response outside the bounded patch interface. An invalid
response is a separate failure category, not evidence that the proposed
algorithm would have failed if allowed to run. These outcomes do not establish
a general effect of memory or compare coding models.

We then repeated the same cases post hoc, marking the failed expression in
a dedicated `rejected_expression` field with a failure verdict and a warning.
Both memory arms still copied it on the row-padding task, and all scores were
unchanged. That is a prompt-format diagnostic, not an independent replicate.

## Run

```sh
python3 -m tools.restart_click_pilot
# With the loopback Qwen server from RESTART_SMOKE_RESULTS.md:
python3 -m tools.restart_click_pilot --model atlas-qwen-coder-0.5b
python3 -m tools.restart_click_pilot --model atlas-qwen-coder-0.5b --structured-negative
```

The first command verifies the clean and broken control fixtures and records
prior failed attempts without contacting a model. For the CPU run we used the
[Qwen2.5-Coder 0.5B Q4_K_M pin and llama.cpp build](RESTART_SMOKE_RESULTS.md)
from the earlier smoke run, seed 73 and temperature zero. No RunPod or GPU.

## Design implication

Keep negative evidence distinct from a recommended procedure. A candidate
runtime guard can check a proposed patch against verified, exactly scoped
negative evidence before attempting it, then request a different proposal or
abstain. Do not treat an approximate match or historical failure on other
inputs as a hard veto. Measure whether the guard reduces actual repeated
attempts at a fixed budget, and preserve successful repairs as the primary
outcome. A blocked repeat alone is not a solved task.
