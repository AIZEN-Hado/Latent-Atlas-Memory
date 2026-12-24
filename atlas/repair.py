"""Rewrite a broken solution using what the library said when it last worked. No model.

A deprecation notice often names the replacement ("`round_` is deprecated ... use `round`").
candidates() turns such notices into rewritten code to try. Nothing here judges the
result: the caller must run each candidate and compare its output with the old one.

Standard library only and valid on Python 3.8, because it runs inside old environments.
"""
import re

_NAME = r"[`'\"]?([A-Za-z_][\w.]*)(?:\(\))?[`'\"]?"
_KIND = r"(?:(?:keyword|argument|parameter|method|function|attribute|module|class|alias)\s+)?"
_FORWARD = re.compile(
    rf"{_NAME}\s+{_KIND}(?:is|are|has been|have been|was|were)\s+(?:now\s+)?"
    rf"(?=deprecated|renamed|moved|replaced|removed).{{0,220}}?"
    rf"(?:\buse|\bin favou?r of|\brenamed to|\breplaced (?:by|with)|\bmoved to)\s+{_NAME}"
    rf"(?=[\s`'\".,;:)(]|$)", re.I | re.S)
_BACKWARD = re.compile(rf"\buse\s+{_NAME}\s+instead of\s+{_NAME}(?=[\s`'\".,;:)(]|$)", re.I)
_SKIP = {"the", "a", "an", "it", "this", "that", "instead", "of", "and", "or"}
LIMIT = 3
_IMPORT = re.compile(r"\s*from\s+\S+\s+import\s+")


def _unimport(cell, word):
    """Drop `word` from a `from x import ...` line, since it now lives elsewhere."""
    lines = []
    for line in cell.splitlines(keepends=True):
        found = _IMPORT.match(line)
        if found:
            names = [n.strip() for n in line[found.end():].strip().strip("()").split(",")]
            kept = [n for n in names if n and n.split(" as ")[0].strip() != word]
            if len(kept) != len(names):
                line = f"{line[:found.end()]}{', '.join(kept)}\n" if kept else ""
        lines.append(line)
    return "".join(lines)


def pairs(notices):
    """(old, new) names in the order the notices give them, each pair once."""
    found = []
    for text in notices:
        for match in _FORWARD.finditer(text):
            found.append(match.groups())
        for match in _BACKWARD.finditer(text):
            found.append(match.groups()[::-1])
    out = []
    for old, new in found:
        old, new = old.strip("."), new.strip(".")
        if old.lower() in _SKIP or new.lower() in _SKIP or old == new:
            continue
        if (old, new) not in out:
            out.append((old, new))
    return out


def candidates(cells, notices, limit=LIMIT):
    """Rewritten copies of cells to try, most direct first."""
    out = []

    def add(cand):
        if cand != list(cells) and cand not in out:
            out.append(cand)

    for old, new in pairs(notices):
        word, swap = old.split(".")[-1], new.split(".")[-1]
        pattern = re.compile(rf"(?<![A-Za-z_]){re.escape(word)}(?![\w])")   # '6H' -> '6h' too
        if not any(pattern.search(c) for c in cells):
            continue
        add([pattern.sub(swap, c) for c in cells])
        if "." in new:                   # a different home: write the full path and import it
            top = new.split(".")[0]
            full = new
            if top == "numpy" and any("np." in c for c in cells):
                full, top = "np." + new.split(".", 1)[1], None
            chain = re.compile(rf"(?<![\w.])[A-Za-z_][\w.]*\.{re.escape(word)}(?![\w])|"
                               rf"(?<![\w.]){re.escape(word)}(?![\w])")
            rewritten = [_unimport(chain.sub(full, c) if not _IMPORT.match(c) else c, word)
                         for c in cells]
            rewritten = [c for c in rewritten if c.strip()]
            add(([f"import {top}\n"] if top else []) + rewritten)
    return out[:limit]
