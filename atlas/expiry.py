"""Estimate which remembered solutions have stopped working, before trusting them.

Three signals that a pass/fail memory throws away:

* What the solution used. If the new environment no longer offers one of those names or
  arguments (see footprint.py), it cannot work, and nothing has to be run to know it.
* A run that passed may have printed a deprecation notice. That is an expiry note
  written by the library itself, sometimes with a date.
* A failure or notice names things. Other lessons that use those names share the risk,
  even if nobody has run them since. A lesson that passed later is cleared.

Nothing here marks a lesson valid. The output is a risk used to choose what to re-run.
"""
from dataclasses import dataclass, field
import re

WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
VERSION = r"v?(\d+(?:\.\d+)+)"
# "removed in 3.0", "in NumPy 2.0 this will raise", "will be an error from version 1.4"
ENDING = r"(?:remov|rais|error|expir|disallow|drop|disabl|no longer|chang|disappear)\w*"
DUE = re.compile(rf"{ENDING}[^.;]{{0,60}}?\b([A-Za-z-]*)\s*(?:version\s*|release\s*)?{VERSION}", re.I)
DUE_BEFORE = re.compile(rf"\b(?:in|from|since|as of)\s+([A-Za-z-]*)\s*(?:version\s*|release\s*)?"
                        rf"{VERSION}[^.;]{{0,60}}?{ENDING}", re.I)

# Beta priors (breaks, survives) for each kind of note, set on the development libraries.
# "none" is the chance per release passed since the lesson was last seen to work.
NOTE_PRIOR = {"absent": (19., 1.), "due": (8., 2.), "early": (1., 9.), "major": (6., 4.), "minor": (2., 8.),
              "none": (.2, 9.8)}
NAMED, UNNAMED = 1., .3                  # weight of a failure that does / does not name a cause


def words(text):
    return frozenset(WORD.findall(text))


def number(version):
    return tuple(int(x) for x in re.findall(r"\d+", version)[:3])


@dataclass
class Lesson:
    library: str
    names: frozenset
    versions: dict = None                # packages at its last pass
    notices: tuple = ()                  # what that pass printed
    clock: int = 0                       # which environment that was


@dataclass
class Cause:
    """Evidence that using one name fails from some version on."""
    failed: float = 0.
    passed: float = 0.
    clock: int = 0                       # latest environment where it failed


@dataclass
class Expiry:
    use_notices: bool = True
    use_causes: bool = True
    lessons: dict = field(default_factory=dict)
    counts: dict = field(default_factory=dict)
    causes: dict = field(default_factory=dict)
    warned: dict = field(default_factory=dict)
    notes: dict = field(default_factory=dict)
    current: dict = None
    clock: int = 0

    def learn(self, key, library, code, versions, notices=()):
        """Store a lesson that has just passed."""
        self.lessons[key] = Lesson(library, words(code))
        for name in self.lessons[key].names:
            self.counts[name] = self.counts.get(name, 0) + 1
        self._enter(versions)
        self._passed(self.lessons[key], versions, notices)

    def _enter(self, versions):
        """Count environments, so age is measured in changes and not in days."""
        if versions != self.current:
            self.current, self.clock = dict(versions), self.clock + 1

    def observe(self, key, versions, outcome, *, message="", cell="", notices=(), absent=()):
        """Record a real re-run. Return nothing: callers read risk() again."""
        self._enter(versions)
        lesson = self.lessons[key]
        note = self._note(lesson, versions, absent)
        broke, held = self.notes.get(note, (0, 0))
        self.notes[note] = (broke + (outcome == "fail"), held + (outcome == "pass"))
        if outcome == "pass":
            self._passed(lesson, versions, notices)
            for name in lesson.names & self.causes.keys():
                self.causes[name].passed += 1
            return
        said = words(message) & lesson.names
        suspects, weight = (said, NAMED) if said else (words(cell) & lesson.names, UNNAMED)
        self._blame(suspects, weight)

    def _passed(self, lesson, versions, notices):
        lesson.versions, lesson.notices, lesson.clock = dict(versions), tuple(notices), self.clock
        for text in notices:
            named = words(text) & lesson.names
            if named:                    # the rarest name is the likeliest subject
                subject = min(named, key=lambda n: (self.counts[n], n))
                self.warned[subject] = (text, dict(versions), self.clock)

    def _blame(self, names, weight):
        share = {n: 1 / self.counts[n] for n in names}
        whole = sum(share.values())
        for name, part in share.items():
            cause = self.causes.setdefault(name, Cause())
            cause.failed += weight * part / whole
            cause.clock = self.clock

    def _note(self, lesson, versions, absent=()):
        """The most alarming kind of notice this lesson carries in this environment."""
        if absent:
            return "absent"
        if not self.use_notices:
            return "none"
        found = [(text, lesson.versions) for text in lesson.notices]
        found += [self.warned[n][:2] for n in lesson.names & self.warned.keys()
                  if self.warned[n][2] > lesson.clock]
        kinds = {self._kind(text, then, lesson.library, versions) for text, then in found}
        return next((k for k in ("due", "major", "minor", "early") if k in kinds), "none")

    @staticmethod
    def _kind(text, then, library, now):
        for pattern in (DUE, DUE_BEFORE):
            for who, version in pattern.findall(text):
                package = who.lower() if who.lower() in now else library
                if package in now:
                    return "due" if number(now[package]) >= number(version) else "early"
        moved = any(number(now[p])[:1] > number(then[p])[:1] for p in (library, "numpy")
                    if p in now and p in then)
        return "major" if moved else "minor"

    def withhold(self, key, versions, absent=()):
        """Distrust without running: something it needs is gone, or its notice is due."""
        note = self._note(self.lessons[key], versions, absent)
        return note in ("absent", "due") and self._chance(note) >= .5

    def _chance(self, note):
        a, b = NOTE_PRIOR[note]
        broke, held = self.notes.get(note, (0, 0))
        return (a + broke) / (a + b + broke + held)

    def risk(self, key, versions, absent=()):
        """Probability that a lesson no longer works. Use it to decide what to re-run."""
        lesson = self.lessons[key]
        note = self._note(lesson, versions, absent)
        safe = 1 - self._chance(note)
        if note == "none":
            safe **= max(1, self.clock + (versions != self.current) - lesson.clock)
        if self.use_causes:
            for name in lesson.names & self.causes.keys():
                cause = self.causes[name]
                if cause.clock > lesson.clock:
                    safe *= 1 - cause.failed / (cause.failed + cause.passed + .5)
        return 1 - safe
