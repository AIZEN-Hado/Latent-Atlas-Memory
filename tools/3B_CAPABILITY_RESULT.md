# 3B CPU gate result

The verified Qwen2.5-Coder 3B Q4_K_M checkpoint scored **2/4** on the unchanged
[development gate](MODEL_CAPABILITY_GATE.md), below the required 3/4.
Clamping and conditional prefixing passed all their checks. Integer grouping
and sign did not produce an expression accepted by the bounded patch interface.
No held-out memory comparison was run with this model.

| CPU model | Fully correct development tasks | Invalid or errored responses | Qualified |
| --- | ---: | ---: | --- |
| 0.5B | 0/4 | 3 | No |
| 1.5B | 1/4 | 3 | No |
| 3B | 2/4 | 2 | No |

The first transient workspace did not yield a recoverable score. The reported
run was restarted from the pinned model and verified full publisher digest,
using [the reproducible runner](RUN_3B_GATE.md). Seed, temperature, candidate
syntax and scorer were unchanged. This comparison measures model behavior in a
particular bounded interface. It neither estimates memory benefit nor decides
whether these models can handle a different repair interface.

The next useful comparison is to freeze **new** development cases and compare
the current response interface with a decoder constrained to the permitted
syntax, holding the model constant. Distinguish syntactically valid but wrong
patches from interface failures. Once a configuration passes, reuse it in the
[history-dependent pilot](HISTORY_NECESSITY_PROTOCOL.md) on held-out cases.
No paid compute or GPU was used.
