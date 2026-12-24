"""Run between a test or build command and the agent: archive everything, pass on a digest.

    pytest -q 2>&1 | python3 atlas/shorten.py SESSION 'pytest -q'

Claude Code gives hooks no way to replace the output of a command that failed, and failing
tests are the outputs that matter. So atlas/hook.py adds this to the end of such commands
before they run. Whatever goes wrong in here, the full output is still passed on.
"""
import os
from pathlib import Path
import re
import shlex
import sys

if __name__ == "__main__":
    sys.path[0] = str(Path(__file__).resolve().parents[1])

LARGEST = 5_000_000
# Only commands that run tests, builds or checks: their output is a report. The output of
# cat, git diff and the like is the content the agent asked for, and is never shortened.
RUNNER = re.compile(r"""
    (cd\ [\w./~-]+\ &&\ )?
    ([A-Z_][A-Z0-9_]*=[\w./:-]*\ )*
    (timeout\ \d+\w?\ |uv\ run\ |poetry\ run\ |bundle\ exec\ |npx\ |pnpm\ exec\ )?
    ( ([\w./-]*/)?python[\d.]*\ -m\ (pytest|unittest|tox|nox|mypy) | ([\w./-]*/)?(pytest|py\.test|tox|nox|mypy|ruff)
    | go\ (test|build|vet) | cargo\ (test|build|check|clippy)
    | (npm|pnpm|yarn|bun)\ (run\ )?(test|build|lint|typecheck|check)[\w:-]*
    | jest | vitest | tsc | eslint | rspec | rake | ctest | make | mvn | gradle | \./gradlew | \./mvnw
    | dotnet\ (test|build) )
    (\ [^;&|<>`$()\n\\]*)?""", re.X)


def wrapped(command, session):
    """The command with its output piped through this file, or None to leave it alone."""
    plain = re.sub(r"\s+2>&1\s*$", "", command.strip())
    if not RUNNER.fullmatch(plain):
        return None
    here = shlex.quote(str(Path(__file__).resolve()))
    return (f"set -o pipefail; {plain} 2>&1 | python3 {here} "
            f"{shlex.quote(session)} {shlex.quote(plain)}")


def unwrapped(command):
    """The command the agent asked for."""
    if command.startswith("set -o pipefail; ") and Path(__file__).name in command:
        return shlex.split(command)[-1]
    return command


def shorten(text, session, command, cwd="."):
    from atlas.digest import digest
    from atlas.hook import clean, store_path
    from atlas.tiers import Tiers
    if digest(text) is None:
        return text                      # short enough; the ordinary hook archives it
    root, path = store_path(cwd)
    if root is None or len(text) > LARGEST:
        return text                      # nowhere to keep the full copy, so do not shorten
    tiers = Tiers(path, session)
    try:
        key = tiers.add("result", clean(f"{command}\n{text}"), clean(f"Bash: {command[:200]}"))
    finally:
        tiers.close()
    return digest(text, key) + "\n"


if __name__ == "__main__":
    raw = sys.stdin.buffer.read()
    try:
        out = shorten(raw.decode(errors="replace"), *sys.argv[1:3], os.getcwd()).encode()
    except BaseException as error:       # losing a digest is fine, losing the output is not
        print(f"atlas memory: {type(error).__name__}: {error}", file=sys.stderr)
        out = raw
    sys.stdout.buffer.write(out)
