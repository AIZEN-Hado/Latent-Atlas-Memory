# Model capability gate, fixed before scoring

The Click, Rich, and attrs trials showed a floor: the 0.5B model could transmit
an answer when supplied but did not solve the scored repairs. Repeating the
same memory comparison under that floor does not establish whether memory
helps a usable agent.

Use `python3 -m tools.model_capability_gate --model ALIAS` against the local
loopback CPU server. Generate a Python return expression once for each of four
disjoint development exercises: integer grouping, numeric clamping, sign, and
conditional text prefixing. Prompts contain no history, answer hint, or scorer
inputs. The harness uses the same JSON response format, 100 completion-token
cap, temperature zero, seed 73, and a bounded expression evaluator. It scores
four checks for each task.

**Gate:** at least three of four tasks must pass all checks, and every response
must be executable in the constrained expression interface. This is an
engineering screen, not a claim of general coding strength. A failure rules
out using that model/interface for the next memory comparison; a pass only
justifies a separately held-out same-model pilot. The exercises here are public
and must never be counted as the memory experiment.
