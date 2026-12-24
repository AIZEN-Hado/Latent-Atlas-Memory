"""Digest long tool output on arrival, so it never fills the context in the first place.

The full text goes to the archive (atlas/tiers.py). The agent gets the lines it is most
likely to act on, in order, with the gaps marked and the archive number to open for the
rest. Lines are chosen, never rewritten, so nothing in a digest is invented. No model.
The one thing it writes itself is a list of the failing tests by file, as their full lines
mostly repeat each other.

Each line is worth the facts it adds that the digest does not hold yet (an error message,
a place in the code, a failing test) for the space it takes. So a hundred lines saying the
same thing cost one line, and different errors do not crowd each other out.
"""
from collections import Counter
import heapq
from math import log2
import re

BUDGET = 3000                            # characters in a digest
WORTH_IT = 2                             # digest only when it at least halves the text
WIDEST = 240
ENOUGH = 4                               # this many of one kind halve the worth of the next
GAP = 24                                 # the room one gap marker takes
ERROR = re.compile(r"((?:\b|\.)(?:[A-Z]\w*)?(?:Error|Exception|Warning|NotFound)(?:: .*|\s*$)|"
                   r"(?i:\b(?:error|panic|fatal|failure)\b\s*(?:\[\w+\])?:).*)")
FINE = re.compile(r"\b(PASSED|SKIPPED|XFAIL|XPASS)\b|\.\.\. (ok|skipped)\b|^\s*(--- PASS|--- SKIP|=== |ok\s)")
MARKED = re.compile(r"^E\s{2,}(\S.*)")   # pytest's own mark for the reason of a failure
FAILED = re.compile(r"^\s*(?:FAILED|ERROR|FAIL:|ERROR:|--- FAIL:?|not ok|FAIL(?= ))\s+(\S+)")
OTHER = re.compile(r"\d|\(|.*:")          # a count or a log line, not a test
SAID = re.compile(r"^\s*[\w./\\-]+\.[A-Za-z]{1,5}:\d+(?::\d+)?:\s+(?!in \w+$)(\S.*)")   # file:line: message
WEAK = re.compile(r"\b(fail\w*|assert\w*|undefined|unresolved|cannot|can't|denied|refused|not found|"
                  r"no such|missing|invalid|unexpected|expected|timed? ?out|conflict)\b", re.I)
RESULT = re.compile(r"\b\d+ (passed|failed|errors?|tests?|warnings?|problems?)\b|^(OK|BUILD)\b|^FAILED \(", re.I)
PLACE = re.compile(r"([\w./\\-]+\.[A-Za-z]{1,5})(?:[:(]|\", line )(\d+)")
OUTSIDE = re.compile(r"site-packages|node_modules|/lib/python|/usr/|go/pkg/mod")
TEST = re.compile(r"(^|[/\\._-])tests?([/\\._-]|$)|_test\.|\.test\.|\.spec\.|conftest", re.I)
VARIES = re.compile(r"0x[0-9a-f]+|\d+", re.I)


def facts(line):
    """What a line tells: {fact: worth}. The same fact in another line is worth nothing."""
    if FINE.search(line):
        return {("line", "fine"): .05}
    found = {}
    failed, error = FAILED.match(line), ERROR.search(line)
    marked = MARKED.match(line) or SAID.match(line)
    if failed:
        found["test", failed.group(1)] = 3.
        found["kind", "failed"] = 3.
    said = marked.group(1) if marked else error.group(1) if error and not failed else None
    if said:
        found["error", VARIES.sub("0", said.strip())[:80]] = 4.
    for path, _ in PLACE.findall(line):
        if not OUTSIDE.search(line):
            found["place", path] = 1.5 if TEST.search(path) else 4.
    if RESULT.search(line):
        found["result", VARIES.sub("0", line.strip())] = 4.
    if not found:
        found["line", VARIES.sub("0", line.strip())] = .6 if WEAK.search(line) else .1
    return found


def failing(lines, room):
    """The failing tests, by file, in as little space as they fit in."""
    files, seen = {}, set()
    for line in lines:
        found = FAILED.match(line)
        path, _, name = found.group(1).rpartition("::") if found else ("", "", "")
        name = re.sub(r"\[.*", "", name)
        if name and (path, name) not in seen and not OTHER.match(name):
            seen.add((path, name))
            files.setdefault(path, []).append(name)
    if len(seen) < 3:
        return ""
    out, left = f"[Failing tests: {len(seen)}]", len(seen)
    for path, names in files.items():
        for i, name in enumerate(names):
            more = f"\n{path + ': ' if path else ''}{name}" if i == 0 else f", {name}"
            if len(out) + len(more) > room:
                return out + f"\n[+{left} more]"
            out, left = out + more, left - 1
    return out


def family(fact):
    return fact[1].split(":")[0] if fact[0] == "error" else fact[0]


def digest(text, key=None, budget=BUDGET):
    """The shorter text, or None when text is short enough to pass on as it is."""
    if len(text) <= budget * WORTH_IT:
        return None
    lines = text.splitlines()
    told = [facts(line) if line.strip() else {} for line in lines]
    for i in range(1, len(lines)):                  # the first marked line is the reason,
        if MARKED.match(lines[i]) and MARKED.match(lines[i - 1]):       # the rest is detail
            told[i] = {("line", lines[i].strip()): .6}
    for i in {0, 1, 2, *range(max(0, len(lines) - 4), len(lines))}:   # what ran, how it ended
        if i < len(lines) and lines[i].strip():
            told[i]["edge", i] = 2.
    names = failing(lines, budget // 3)
    if names:
        told = [{f: w for f, w in t.items() if f[0] != "test"} for t in told]
    often = Counter(fact for t in told for fact in t if fact[0] == "error")
    known, keep, room, used = set(), set(), budget - 160 - len(names), Counter()

    def rate(i):
        worth = 0.
        for fact, w in told[i].items():
            if fact not in known:                       # an error behind many failures is worth
                w *= 1 + log2(often[fact]) / 2 if fact in often else 1      # more, and the
                worth += w / (1 + used[family(fact)] / ENOUGH)              # tenth name less
        return worth / (min(len(lines[i]), WIDEST) + GAP)
    queue = [(-rate(i), i) for i in range(len(lines)) if told[i]]
    heapq.heapify(queue)
    while queue and room > 30:
        old, i = heapq.heappop(queue)
        now = -rate(i)
        if now > old + 1e-12:                           # others have told part of it since
            if now < 0:
                heapq.heappush(queue, (now, i))
            continue
        cost = min(len(lines[i]), WIDEST) + 1 + (0 if i - 1 in keep or i + 1 in keep else GAP)
        if cost <= room:
            room -= cost
            keep.add(i)
            used.update({family(fact) for fact in told[i]} if told[i].keys() - known else ())
            known.update(told[i])
    out, last = [], -1
    for i in sorted(keep):
        if i > last + 1:
            out.append(f"[... {i - last - 1} lines ...]")
        line = lines[i]
        out.append(line if len(line) <= WIDEST else line[:WIDEST - 3] + "...")
        last = i
    if last < len(lines) - 1:
        out.append(f"[... {len(lines) - 1 - last} lines ...]")
    where = f" Full output is archived: memory_open {key}, or memory_search." if key else ""
    return f"[Digest: {len(keep)} of {len(lines)} lines.{where}]\n" + "\n".join(([names] if names else []) + out)
