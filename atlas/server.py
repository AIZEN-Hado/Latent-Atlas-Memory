"""Offer the project memory to coding agents over MCP (stdio). Standard library only.

    claude mcp add atlas -- python3 -m atlas.server /path/to/project

Tools: memory_begin, memory_finish, memory_forget for notes on finished tasks, and
memory_keep, memory_search, memory_open for the running session's archive (atlas/tiers.py). The project is fixed when the server
starts, so an agent cannot point it at another folder.
"""
import json
import subprocess
import sys

from atlas.hook import clean, store_path
from atlas.session import ProjectMemory
from atlas.tiers import Tiers

TEXT, FLAG = {"type": "string"}, {"type": "boolean"}
TOOLS = [
    dict(name="memory_begin", description="Call once when starting a coding task, before "
         "searching the code. Returns likely files and tests, similar past commits, and notes "
         "from earlier sessions with their current status. Treat it all as evidence to verify.",
         inputSchema=dict(type="object", properties=dict(
             task=dict(TEXT, description="The task in the user's words")), required=["task"])),
    dict(name="memory_finish", description="Call when a task ends, only if it taught something "
         "a later session could not see from the code: a cause, a trap, a command that is "
         "needed, or an approach that failed. Never include secrets or personal data.",
         inputSchema=dict(type="object", properties=dict(
             task=TEXT, note=dict(TEXT, description="What was learned, under 600 characters"),
             worked=dict(FLAG, description="False for an approach that failed"),
             checked=dict(FLAG, description="True only if a test or command confirmed it"),
             commands=dict(type="array", items=TEXT, description="Commands that confirmed it"),
             files=dict(type="array", items=TEXT, description="Files it is about. Defaults to "
                        "uncommitted changes, so pass them if the work is already committed"),
             replaces=dict(type="integer", description="Number of an older note this corrects")),
             required=["task", "note", "worked"])),
    dict(name="memory_keep", description="Keep a goal, rule or decision word for word in the "
         "working context for the rest of this session, through any compaction.",
         inputSchema=dict(type="object", properties=dict(
             kind=dict(TEXT, enum=["goal", "rule", "decision"]), text=TEXT,
             replaces=dict(type="integer", description="Number of the item this corrects")),
             required=["kind", "text"])),
    dict(name="memory_search", description="Search everything seen in this and earlier sessions: "
         "files read, command output, requests. Use it before reading or running something "
         "again. Naming a function or file works best.",
         inputSchema=dict(type="object", properties=dict(query=TEXT), required=["query"])),
    dict(name="memory_open", description="Read an archived item word for word by its number.",
         inputSchema=dict(type="object", properties=dict(
             id=dict(type="integer"), start=dict(type="integer", description="First character")),
             required=["id"])),
    dict(name="memory_forget", description="Delete a note for good, by its number.",
         inputSchema=dict(type="object", properties=dict(id=dict(type="integer")),
                          required=["id"])),
]


def archive(repo, name, given):
    path = store_path(repo)[1]
    if path is None:
        raise ValueError("not a git repository")
    tiers = Tiers(path)
    try:                                 # work in the session that was active last
        last = tiers.db.execute("SELECT session FROM items ORDER BY id DESC LIMIT 1").fetchone()
        tiers.session = last[0] if last else "main"
        if name == "memory_keep":
            if given["kind"] not in ("goal", "rule", "decision"):
                raise ValueError("kind must be goal, rule or decision")
            text = clean(given["text"])
            old = given.get("replaces")
            key = tiers.replace(old, given["kind"], text) if old else tiers.add(given["kind"], text)
            return f"Kept as #{key}."
        if name == "memory_open":
            return tiers.open(given["id"], given.get("start", 0)) or "Nothing there."
        found = tiers.search(given["query"])
        return "\n\n".join(f"#{k}{f' {source}' if source else ''} (part {place + 1}):\n{body.strip()}"
                           for k, place, source, body in found) or "Nothing found."
    finally:
        tiers.close()


def call(repo, name, given):
    if name in ("memory_keep", "memory_search", "memory_open"):
        return archive(repo, name, given)
    memory = ProjectMemory(repo)         # reopened each time, to see new commits and branches
    try:
        if name == "memory_begin":
            return memory.begin(given["task"])["text"]
        if name == "memory_finish":
            return "Saved as note #%d." % memory.finish(
                given["task"], given["note"], given["worked"], given.get("checked", False),
                given.get("files"), given.get("commands", ()), given.get("replaces"))
        if name == "memory_forget":
            return "Forgotten." if memory.forget(given["id"]) else "No such note."
        raise ValueError(f"unknown tool {name}")
    finally:
        memory.close()


def answer(repo, message):
    """The reply to one JSON-RPC message, or None for a notification."""
    if "id" not in message:
        return None
    reply, method, params = dict(jsonrpc="2.0", id=message["id"]), message.get("method"), \
        message.get("params") or {}
    if method == "initialize":
        reply["result"] = dict(protocolVersion=params.get("protocolVersion", "2025-06-18"),
                               capabilities=dict(tools={}),
                               serverInfo=dict(name="latent-atlas", version="0.1.0"))
    elif method == "ping":
        reply["result"] = {}
    elif method == "tools/list":
        reply["result"] = dict(tools=TOOLS)
    elif method == "tools/call":
        try:
            text, failed = call(repo, params.get("name"), params.get("arguments") or {}), False
        except (ValueError, KeyError, TypeError) as error:
            text, failed = f"Not done: {error}", True
        except subprocess.CalledProcessError as error:
            text, failed = f"git failed: {(error.stderr or '').strip()[:300]}", True
        reply["result"] = dict(content=[dict(type="text", text=text)], isError=failed)
    else:
        reply["error"] = dict(code=-32601, message=f"unknown method {method}")
    return reply


def main(repo):
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            reply = answer(repo, json.loads(line))
        except ValueError:
            reply = dict(jsonrpc="2.0", id=None, error=dict(code=-32700, message="invalid JSON"))
        if reply is not None:
            print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -m atlas.server /path/to/project")
    main(sys.argv[1])
