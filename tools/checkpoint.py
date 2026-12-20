"""Refresh resumable status; never commit, push, or infer progress."""
import argparse
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def replace(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        f.write(text)
    os.replace(f.name, path)

def checkpoint():
    parts = ["# Current work\n\nRead only your lane before resuming.\n"]
    for name in ("codex", "claude"):
        parts.append((ROOT / "docs" / "handoffs" / f"{name}.md").read_text(encoding="utf-8").replace("# ", "## ", 1))
    result = "\n".join(parts)
    status = ROOT / "docs" / "STATUS.md"
    if not status.exists() or status.read_text(encoding="utf-8") != result:
        replace(status, result)
    replace(ROOT / ".atlas" / "heartbeat", datetime.now(timezone.utc).isoformat() + "\n")

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--watch", action="store_true")
    args = cli.parse_args()
    try:
        checkpoint()
        while args.watch:
            time.sleep(10)
            checkpoint()
    except KeyboardInterrupt:
        checkpoint()
