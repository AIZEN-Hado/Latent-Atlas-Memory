# CPU model qualification results

The [capability gate](MODEL_CAPABILITY_GATE.md) was published before we scored
either model in this comparison. It requires at least three of four fully
correct development tasks and no invalid or errored expression. A pass permits
a diagnostic real-source replay; it does not establish that a model can use
memory or solve general tasks.

| Model | Tasks passed | Invalid/errored responses | Gate |
| --- | ---: | ---: | ---: |
| Qwen2.5-Coder 0.5B Q4_K_M | 0/4 | 3 | Fail |
| Qwen2.5-Coder 1.5B Q4_K_M | 1/4 | 3 | Fail | |

The qualified-model repair replay was skipped. A post-hoc diagnostic reissued
the 1.5B failures and inspected the expressions. On integer grouping, it used
floating-point division despite the task constraint. On sign and conditional
prefixing, it emitted statements rather than a valid return expression. Removing
a bare `return` wrapper or code fences did not rescue any failure. This leaves
the frozen gate intact. The model ran successfully; the score concerns the
candidate's behavior at the repair interface, not memory quality.

The CPU runtime was [llama.cpp b13548](https://github.com/ggml-org/llama.cpp/releases/tag/b13548).
The smaller model pin is in [the prior smoke report](RESTART_SMOKE_RESULTS.md).
The [1.5B model](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF)
was pinned to `f86cb2c1fa58255f8052cc32aeede1b7482d4361` and its
Q4_K_M artifact was verified against the publisher's SHA-256 digest
`cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046`.
Both ran on CPU at seed 73, temperature zero, and the same response format
and token cap. No account or paid compute was used.

The current repaired functions are controlled development fixtures by now.
A stronger follow-on makes earlier evidence necessary: pair fresh checkouts
whose visible task and code look the same but have different prior accepted
behavior, retain measured examples from earlier sessions, and hide the
matching tests. Compare strongest flat/recency baselines, exact scope and the
learned method at a fixed tool and context budget. Use a swapped-history
control so that extra tokens or publicly seen code can't explain the result.
