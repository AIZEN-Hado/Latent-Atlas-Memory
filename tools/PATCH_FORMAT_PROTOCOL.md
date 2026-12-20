# Paired patch format test

Use four new public development cases: interval length, distance from a range,
shorter-string tie breaking and exactly one value above a threshold. Freeze
cases and grading before generation. Pair the same pinned Qwen Coder 3B CPU
model, prompt, token cap (100), seed (73), temperature (zero), scoring and
permitted operations. Only change decoding: standard JSON schema versus a
GBNF grammar restricting the expression inside the same JSON key. Reverse
arm order on alternating tasks.

First verify the endpoint actually honors grammar by forcing a singleton
against a contrary request. Score usable outputs and fully correct tasks
separately. Retain the engineering qualification bar of at least 3/4 fully
correct and all responses usable, labeled for this new set and interface,
not a retroactive pass of the original gate. Missing the gate stops a live
history comparison. Passing only permits an independent memory test.

Run `python3 -m tools.compare_patch_formats --model qwen-coder-3b` against
the local server from [RUN_3B_GATE.md](RUN_3B_GATE.md). The grammar is a
subset of the bounded expression surface; the same independent validator
and behavioral tests run in both arms. This does not establish a broader
coding ability or memory benefit.
