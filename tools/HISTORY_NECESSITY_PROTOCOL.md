# History-dependent restart pilot

**Claim to test:** Given the same bounded context and model, accurate evidence
from a prior session improves recovery of a behavior that the current checkout
doesn't identify. This isn't a test of whether a larger prompt generally helps.

## Matched pairs

Make each pair from the same benign public repository revision. Both variants
receive the same code, task wording, current input evidence, tools and scorer
contract. They differ only in an earlier accepted behavior recorded by a trusted
run. For example, one workspace used stable insertion order for ties and
another used an explicit alphabetical convention. Recreate those prior versions
and measure a few examples; store verified observations, never the former
implementation or hidden test cases. Make both expectations reasonable from
the current checkout, and give neither a visible identifier that leaks its
expectation. Use deterministic fresh model sessions after the restart.

## Controls

1. No history: report results separately instead of padding with bogus content.
2. Best flat retrieval: give it the same authorized episode pool, evidence
   budget and current metadata as Atlas.
3. Exact verified scope: retrieval may use the current scope but cannot change
   tool budgets, see grading outcomes or bypass checks.
4. Swapped evidence: replace the chosen historical observation with the other
   variant's observation, serialized to the same token budget with scope
   metadata held constant. Use only public fixtures; keep this diagnostic arm
   separate from normal access-aware retrieval. It tests sensitivity to
   evidence, not the access implementation.
5. Optional applicability ablation: compare the same Atlas retrieval pipeline
   with learned predicates enabled and disabled. Use only earlier, independently
   verified training episodes. Don't count the exact-scope control as evidence
   of learning.

Include some cases with current evidence that invalidates an old convention.
Correct behavior in these cases is to verify or ignore it. Acquire a model
capability control on disjoint development tasks before comparing scored arms.

## Scoring and stop rules

Use both paired task pass and **pair-complete recovery** (both sides of the
same-looking pair pass). A deterministic implementation using no side-specific
information cannot solve both variants if the hidden checks are incompatible.
Report false adoption of swapped or stale evidence independently. Do not
count an abstention or blocked repeat as a repair. Keep the scorer and
scenario labels out of the candidate prompt and report token use and retries.

Before the first scored run, freeze the source pins, episode-selection rules,
alternatives, scoring rules and memory budgets. Keep development and sealed
pairs separate by repository owner and task family; publishing the protocol
does not make the fixture outcomes independent. A deterministic scripted solver
can validate that the pair is discriminating, but is not an agent result.

## Scripted wiring check

Run `python3 -m tools.history_pair_smoke`. Two otherwise indistinguishable
synthetic ranking tasks use insertion-order vs alphabetical tie breaking.
The two prior observations serialize to 59 bytes each. The reader reopens
its database and checks the authorized scope. The fixed no-history policy
passes one of two cases, the matched history passes both, and swapped history
passes neither. This proves the toy pair distinguishes histories, not that a
model used them or that Atlas beat another retrieval method.
