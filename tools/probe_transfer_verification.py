"""Visible CPU probe on a frozen copy of this project's actual Python sources."""
from collections import Counter
from pathlib import Path

from atlas.conditions import Outcome, fit
from atlas.verify import Probe, verify_transfer

ROOT = Path(__file__).resolve().parents[1]
SENTINEL = "atlas/conditions.py"
NAMES = ("atlas/__init__.py", "atlas/store.py", SENTINEL, "atlas/verify.py",
         "memory.py", "tools/checkpoint.py", "tests/unit/test_engine_contract.py")
BAD = b"\ndef broken(\n"


class Snapshot:
    def __init__(self, sources):
        self._sources = dict(sources)
        self._checked = {}
        self.work = Counter()

    def compiles(self, name):
        if name not in self._checked:
            source = self._sources[name]
            self.work.update(files=1, source_bytes=len(source))
            try:
                compile(source, name, "exec", dont_inherit=True)
            except SyntaxError:
                self._checked[name] = False
            else:
                self._checked[name] = True
        return self._checked[name]

    def probe(self):
        return Probe.CLEAR if self.compiles(SENTINEL) else Probe.COUNTEREXAMPLE

    def full(self):
        # The verification target is a boolean, so any failure is sufficient.
        return all(self.compiles(name) for name in NAMES)


def experiment():
    sources = {f: (ROOT / f).read_bytes() for f in NAMES}
    training = [
        Outcome(str(repo), {"layout": layout}, layout == "familiar")
        for repo in range(5) for layout in ("familiar", "unfamiliar")
    ]
    model = fit(training, ["layout"])
    profiles = (
        ("clean", "familiar", None),
        ("sentinel-failure", "familiar", SENTINEL),
        ("elsewhere-failure", "familiar", "memory.py"),
        ("sentinel-failure-new-layout", "novel", SENTINEL),
        ("clean-unfamiliar", "unfamiliar", None),
    )
    for case, layout, broken in profiles:
        modified = dict(sources)
        if broken:
            modified[broken] += BAD
        advice = model.predict({"layout": layout})
        for method, signal in (
            ("trust-memory", advice), ("full-only", None),
            ("always-probe", True), ("memory-gated", advice)
        ):
            snap = Snapshot(modified)
            if method == "trust-memory":
                result = advice
            else:
                result = verify_transfer(signal, probe=snap.probe,
                                         full_check=snap.full).passed
            yield case, method, result, broken is None, snap.work


if __name__ == "__main__":
    print("case                         method          verdict  expected  files  source_bytes")
    for case, method, result, truth, work in experiment():
        print(f"{case:29}{method:16}{str(result):9}{str(truth):10}"
              f"{work['files']:5}{work['source_bytes']:14}")
