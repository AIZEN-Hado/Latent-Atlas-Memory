# Does learned memory pick a better first check?

**Not on this workload.** Try the smallest-file-first baseline before adding
learned ordering here. It used fewer source bytes than either learned policy
under the broad scope, and tied them under the library-only scope.

## Method

On ten public Python repositories at [pinned revisions](check_order_corpus.json),
ask whether every eligible source file parses under each grammar from Python 3.7
through 3.11. This is a syntax audit using CPython 3.12.16's
`ast.parse(feature_version=...)`, not a test of runtime compatibility. The
parser is a best-effort approximation of older grammars. No code was extracted
to run, imported, or executed from these repositories.

For each target, train from complete parser outcomes from the *other* owners.
Both PSF projects are held out together when either is the target. The learned
policy scores files by historical failure probability (file role, optionally
conditioned on target grammar) divided by source size with a 1 KiB floor.
Baselines use alphabetical paths, smallest files first, and largest files first.
Every policy stops at the first syntax counterexample or checks all files on a
pass. The replay precomputes parse outcomes; costs are files checked and bytes
presented to the parser, not measured runtime or disk traffic. Learning and
sorting overhead are not included. Target archives are public and selected for
convenience; the owners and reused files across grammar versions are not
independent samples.

## Results

| Ordering policy | Broad scope files | Broad scope bytes | Library scope files | Library scope bytes |
| --- | ---: | ---: | ---: | ---: |
| Alphabetical paths | 9,585 | 61,430,552 | 5,228 | 33,035,536 |
| Smallest first | 9,603 | 52,824,820 | 5,282 | 32,970,059 |
| Largest first | 9,572 | 67,170,448 | 5,240 | 35,171,699 |
| Historical failure by role | 9,599 | 53,737,451 | 5,282 | 32,970,059 |
| Historical failure by role and grammar | 9,611 | 53,526,534 | 5,282 | 32,970,059 |

All five policies agreed with exhaustive parse verdicts. Ten of 50 broad-scope
audits failed; broad scope included tests and examples, including deliberately
invalid parser examples in Black. The post-hoc sensitivity run kept only files
classified as library source by the path heuristic, and three of 50 failed.
This split is not a definitive distribution manifest. Two initially selected
Pallets releases were not included because their pin lookups returned HTTP 403.
The ranking's 12.9% reduction against alphabetical order is not a win over the
best baseline on parsed bytes. Files checked and source bytes are separate costs:
smallest-first minimizes neither file count nor necessarily elapsed time.

## Reproduce

```sh
python3 -W ignore::SyntaxWarning -m tools.probe_check_order
python3 -W ignore::SyntaxWarning -m tools.probe_check_order --library-only
```

[Trial-level results](check_order_results.csv) include both scopes. The command
downloads those exact public archive revisions to the ignored local cache if
needed. No fixture contents are shipped in this branch.

## Decision

Keep learned checks advisory and out of the default ordering path. Move the
evaluation target to tasks where memory can provide information the current
checkout lacks: earlier failed fixes, cross-repo incidents, and documented
exceptions. Compare same-model agents at a fixed context and tool budget,
using no memory, recency, flat retrieval, and version-aware memory. Task success,
incorrect reuse, repeated work, and abstentions matter more than this proxy.
