"""Offline transfer hypotheses, not verified evidence or authorization."""
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations, product

Predicate = tuple[str, str, bool]  # field, value, equality (rather than inequality)
Guard = tuple[Predicate, ...]


@dataclass(frozen=True)
class Outcome:
    workspace: str
    fields: Mapping[str, str]
    passed: bool


@dataclass(frozen=True)
class Model:
    guards: tuple[Guard, ...]
    vocabulary: tuple[tuple[str, frozenset[str]], ...]

    def predict(self, fields: Mapping[str, str]) -> bool | None:
        """Return a unanimous hypothesis, or abstain. Never certifies an action."""
        if not self.guards:
            return None
        known = dict(self.vocabulary)
        answers = set()
        for guard in self.guards:
            # Missing/unseen inputs are not proof that an inequality is true.
            if any(fields.get(k) not in known[k] for k, _, _ in guard):
                return None
            answers.add(_matches(guard, fields))
        return answers.pop() if len(answers) == 1 else None


def _matches(guard: Guard, fields: Mapping[str, str]) -> bool:
    return all((fields[k] == value) == equality for k, value, equality in guard)


def fit(outcomes: Iterable[Outcome], fields: Sequence[str], *,
        min_workspaces: int = 3, max_errors_per_workspace: float = 0.10) -> Model:
    """Fit the simplest qualifying conjunctions from verified binary outcomes.

    Use one action/topic per fit and caller-approved features, not repo names.
    Score candidates on the same complete observations. Require both predicted
    sides and matched outcomes on both sides in multiple workspaces. Reject a
    guard if it fits any contributing workspace poorly. Keep tied explanations
    rather than treating arbitrary feature order as causal evidence.
    """
    names = tuple(sorted(set(fields)))
    if len(names) != len(fields) or not 1 <= len(names) <= 8 or not all(names):
        raise ValueError("expected one to eight distinct, nonempty features")
    if min_workspaces < 2 or not 0 <= max_errors_per_workspace < 0.5:
        raise ValueError("invalid support or error threshold")
    rows = [row for row in outcomes if row.workspace and all(row.fields.get(k) for k in names)]
    vocabulary = tuple((k, frozenset(row.fields[k] for row in rows)) for k in names)
    if any(len(v) > 8 for _, v in vocabulary):
        raise ValueError("features must have at most eight observed values")
    options = {k: tuple((k, v, eq) for v in sorted(vals)
                       for eq in ((True,) if len(vals) == 2 else (True, False)))
               for k, vals in vocabulary if len(vals) >= 2}
    totals = Counter(row.workspace for row in rows)
    best_score = None
    best = []
    for size in (1, 2):
        for group in combinations(options, size):
            for guard in product(*(options[k] for k in group)):
                correct = {True: set(), False: set()}
                errors = Counter()
                for row in rows:
                    guess = _matches(guard, row.fields)
                    if guess == row.passed:
                        correct[guess].add(row.workspace)
                    else:
                        errors[row.workspace] += 1
                if min(map(len, correct.values())) < min_workspaces:
                    continue
                rates = [errors[k] / n for k, n in totals.items()]
                worst = max(rates)
                if worst > max_errors_per_workspace:
                    continue
                score = (worst, sum(rates), size)
                if best_score is None or score < best_score:
                    best_score, best = score, [guard]
                elif score == best_score:
                    best.append(guard)
    return Model(tuple(best), vocabulary)
