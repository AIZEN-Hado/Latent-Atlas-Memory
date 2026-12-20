# Restart recovery pilot: measure the effect of memory

**Decision:** Freeze a small same-model pilot before expanding the memory engine.
The check-order study did not beat smallest-first. This pilot asks a different
question: can an agent use evidence from an earlier session to avoid rework
or solve a task after the live conversation is gone?

## Three separable claims

1. **Continuity:** Real prior episodes beat a fresh session with no external memory.
2. **Retrieval:** Atlas beats strong flat retrieval with the same episodes and budget.
3. **Learning:** Atlas with learned applicability beats the same Atlas engine with
   applicability learning disabled. If not, do not credit the algorithm.

Use a trivial handoff control (last-session summary) as a secondary baseline if
budget allows. Before enabling paid runs, confirm the task fixtures, scoring,
and total cost. The model used to design the experiment is separate from the
pinned agent model used in every arm.

## One paired trial

- Freeze one repository snapshot, environment, task, tools, model identifier,
  reasoning effort, token limits, and stopping rules. Give all arms the same
  starting snapshots and task instructions, and vary only memory.
- Capture session A once as a separate read-only episode bundle available to the
  historical arms. Record actual commands, result excerpts, timestamps, and
  code/environment references. Do not include future tests, final patches, or
  a specially written answer-bearing hint.
- Fork identical clean worktrees for session B, with new model conversations.
  Preserve the same ordinary files and Git history across arms. The no-memory
  arm can still inspect the current checkout and rerun checks. Give the other
  arms the same authorized episode pool and evidence token cap. No-memory
  gets the same total per-task budget, not extra calls to compensate.
- Run each arm on independent worktrees, rotate arm order, and freeze the search
  data before each run. Write no trial outcomes back into the store used by
  another arm. Grade the resulting patch in a separate harness.

## Small, discriminating fixture grid

Dry-run initially with a scripted agent for wiring and accounting, not as
research evidence. For a first live pilot, use 12 paired tasks across at
least four distinct repository owners and separate task families. The sample
is diagnostic, not powered for a superiority claim. A clean split excludes
duplicate incidents and variations on the same fix across tuning and test.

Include these four categories; counterbalance the wording and context size:

| Task family | The right use of memory |
| --- | --- |
| Prior failed fix | Avoid a diagnostic or patch already disproved under still-matching conditions; allow a valid alternate solution. |
| Changed assumptions | Recheck or ignore an older pass when inputs changed; deliberate reruns here are useful, not rework. |
| Rare old incident | Recover a relevant evidence record buried under distractors; do not require recalling a particular wording. |
| No useful history | Abstain rather than force old advice into the current task. |

Add a matched history-swap check on a small subset: provide irrelevant but
plausible notes with the same token budget and access permissions, then see
whether performance follows evidence quality rather than extra tokens. Keep
the wrong history advisory; it cannot replace local verification.

## Score before reading results

- **Primary:** paired hidden-test pass/fail on the final patch, including unchanged
  behavior. Show per-arm totals, paired wins and losses, and category breakdown.
- **Secondary:** verified repeated failures and avoidable reruns, verified
  stale recommendations acted on, total input/output tokens and tool calls.
  Do not count every repeat as a mistake; apply the frozen code/environment
  rule. Missing memory evidence and build failures are separate categories.
- **Diagnostic:** useful evidence IDs, actual bytes/tokens surfaced, search
  latency, and archive size. Increase distractors without changing prompt or
  tool limits; the generated context must actually exceed what could fit in
  one call. Check across multiple recorded episodes before claiming growth
  improves the agent.
- Track hard failures explicitly. One clear counterexample is enough to reject
  a correctness guarantee; the small pilot cannot prove safety. Freeze gates
  and splits before the first scored run. Once test outcomes are seen, those
  tasks are development data for subsequent iterations.

Advance only if there is a plausible improvement over the **strongest** matched
control, not merely over no memory. A same-model pilot is the first gate;
replicate on a larger held-out set and then a second model before claiming
generalization. No end-to-end live-agent result is claimed here.
