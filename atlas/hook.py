"""Make the multi-tier memory automatic in Claude Code.

    python3 -m atlas.hook settings        prints the hooks to add to .claude/settings.json

Every request, file read or edited, and command output is archived as it happens. When
Claude Code compacts or resumes a session, the working context is rebuilt from the archive
and handed back. Data stays in the project's .git folder. Values that look like keys or
passwords are blanked first, and files such as .env are skipped. A failure here is reported
on stderr and never stops the agent.
"""
import json
from pathlib import Path
import re
import subprocess
import sys

from atlas.session import SECRET
from atlas.tiers import CHARS_PER_TOKEN, Tiers

BUDGET = 3000                            # tokens; Claude Code caps hook text at 10,000 characters
LARGEST = 200_000
PRIVATE = re.compile(r"(^|/)(\.env[^/]*|[^/]*\.(pem|key|p12|pfx)|id_[a-z0-9]+|credentials[^/]*|"
                     r"\.npmrc|\.netrc|\.pypirc)$", re.I)
FILE_TOOLS = ("Read", "Edit", "Write", "MultiEdit", "NotebookEdit")
KEY_BLOCK = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY.*?(-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S)


def store_path(cwd):
    """The archive for the repository at cwd, or None outside a repository."""
    found = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel", "--absolute-git-dir"],
                           capture_output=True, text=True)
    if found.returncode:
        return None, None
    root, folder = found.stdout.splitlines()
    return Path(root), Path(folder, "atlas-tiers.sqlite")


def clean(text):
    return SECRET.sub("[removed]", KEY_BLOCK.sub("[removed]", text))


def tool_item(event, root):
    """(text, source) worth archiving from one tool call, or None."""
    name, given = event.get("tool_name", ""), event.get("tool_input") or {}
    if name.startswith("mcp__") and "memory_" in name:
        return None                      # do not archive the memory's own answers
    if name in FILE_TOOLS:
        path = Path(given.get("file_path") or given.get("notebook_path") or "")
        full = (path if path.is_absolute() else root / path).resolve()
        if not full.is_relative_to(root.resolve()) or PRIVATE.search(full.as_posix()) \
                or not full.is_file() or full.stat().st_size > LARGEST:
            return None
        return full.read_text(errors="replace"), full.relative_to(root.resolve()).as_posix()
    said = event.get("tool_response")
    if isinstance(said, dict) and ("stdout" in said or "stderr" in said):
        said = "\n".join(x for x in (said.get("stdout"), said.get("stderr")) if x)
    elif not isinstance(said, str):
        said = json.dumps(said, ensure_ascii=False)
    what = given.get("command") or json.dumps(given, ensure_ascii=False)
    if any(PRIVATE.search(w.strip("'\"")) for w in what.split()):
        return None
    if len(said) > LARGEST:
        said = said[:LARGEST // 2] + "\n[...]\n" + said[-LARGEST // 2:]
    return f"{what}\n{said}", f"{name}: {what[:200]}"


def handle(event):
    """What to print for one hook event, or None."""
    root, path = store_path(event.get("cwd") or ".")
    if root is None:
        return None
    tiers, kind = Tiers(path, event.get("session_id") or "main"), event.get("hook_event_name")
    try:
        if kind == "UserPromptSubmit" and event.get("prompt", "").strip():
            first = not tiers.db.execute("SELECT 1 FROM items WHERE session=? AND kind='goal'",
                                         (tiers.session,)).fetchone()
            tiers.add("goal" if first else "message", clean(event["prompt"]))
        elif kind == "PostToolUse":
            item = tool_item(event, root)
            if item and item[0].strip():
                tiers.add("result", clean(item[0]), clean(item[1]))
        elif kind == "SessionStart" and event.get("source") in ("compact", "resume"):
            asked = [r[0] for r in tiers.db.execute(
                "SELECT text FROM items WHERE session=? AND kind IN ('goal','message') "
                "ORDER BY id DESC LIMIT 3", (tiers.session,))]
            if not asked:
                return None
            latest = "The user's latest request: " + asked[0].strip()[:1200] + "\n\n"
            room = BUDGET - len(latest) // CHARS_PER_TOKEN - 1
            return json.dumps(dict(hookSpecificOutput=dict(
                hookEventName="SessionStart",
                additionalContext=latest + tiers.context("\n".join(asked), room))))
    finally:
        tiers.close()
    return None


def settings():
    """Hooks for .claude/settings.json, pointing at this copy of the code."""
    home = Path(__file__).resolve().parents[1]
    run = dict(type="command", command=f'PYTHONPATH="{home}" python3 -m atlas.hook', timeout=30)
    return dict(hooks=dict(
        UserPromptSubmit=[dict(hooks=[run])],
        PostToolUse=[dict(matcher="*", hooks=[run])],
        SessionStart=[dict(matcher="compact|resume", hooks=[run])]))


if __name__ == "__main__":
    if sys.argv[1:] == ["settings"]:
        print(json.dumps(settings(), indent=2))
    else:
        try:
            said = handle(json.load(sys.stdin))
            if said:
                print(said)
        except Exception as error:       # the agent's work matters more than its memory
            print(f"atlas memory: {type(error).__name__}: {error}", file=sys.stderr)
