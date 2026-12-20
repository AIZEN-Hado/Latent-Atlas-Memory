# Working agreement for Claude and Codex

## Start here

1. Read `docs/STATUS.md` and your own handoff in `docs/handoffs/`.
2. Read only the relevant headings in `docs/RESEARCH_PLAN.md`, then inspect your owned files.
3. Do one small task with a stopping condition. Record exactly what ran and where to resume.

**Fixed goal:** Demonstrate that accumulated experience helps the same agent solve unfamiliar tasks after context resets, at a fixed per-call context budget. We are testing effective access beyond the context window, not claiming a literally unlimited context window. Everything, Git, SQLite, embeddings, and the choice of model are replaceable.

## Work split

| Lane | Owns | First independent milestone |
| --- | --- | --- |
| Codex (engine) | `memory.py`, `atlas/`, `tests/unit/`, `tools/`, `docs/handoffs/codex.md` | Freeze the event and recall interface; preserve evidence across restart; distinguish applicable, stale, conflicting, unknown, and denied |
| Claude (evaluation) | `benchmarks/`, `tests/eval/`, `docs/EVALUATION.md`, `docs/handoffs/claude.md` | Build held-out chronological episode streams with shifts, rare incidents, local overrides, and no-answer cases; implement fair baselines |
| Shared | `README.md`, `AGENTS.md`, `docs/RESEARCH_PLAN.md`, `docs/STATUS.md` | Change these only through a small reviewed update. The checkpoint tool alone updates generated status during a session |

Work in separate branches or worktrees, e.g. `codex/memory-core` and `claude/eval-suite`. Do not start the other lane, rewrite its files, or duplicate its tasks. Claude can use a fake store implementing the proposed interface; Codex must not inspect sealed answers when tuning. Propose interface changes in your handoff before touching both sides. Combine through a reviewed integration branch.

## Preserve context on interruption

Use `python3 tools/checkpoint.py --watch` while actively working. The watcher writes an atomic local heartbeat every 10 seconds and refreshes shared status when a lane handoff changes. It does not guess progress, run when stopped, commit, push, or cost money. Save task changes to your lane handoff as soon as they happen, then run `python3 tools/checkpoint.py` at each decision, test result, blocker, or stop. Use one watcher per worktree. Merge only each lane's handoff; regenerate status after combining branches.

Keep a handoff under 25 lines: goal, branch or commit, changed files, exact command and outcome, unresolved issue, next command. Keep explanations and logs in a separate file; link them. On resumption read the handoff, not the complete chat or history. End the active session with a clean checkpoint even when the result is negative.

## Guardrails

Default to reproducible CPU runs. Do not create accounts, start paid services, connect personal credentials, publish private data, or push beyond the approved repo. Paid jobs require specific owner approval. Keep raw personal chats, real company data, secrets, local paths, and private logs out of public files. Cite research and preserve license notices; no promotional branding or claims unsupported by runs.
