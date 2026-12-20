"""A small compositional state for advisory, scoped precedence lessons."""
from dataclasses import dataclass


@dataclass(frozen=True)
class PrecedenceState:
    scope: str
    roles: tuple[str, ...]
    reach: tuple[int, ...]

    @classmethod
    def compile(cls, scope, roles, observations):
        """Compile trusted (scope, winner, loser) outcomes into bit rows."""
        roles = tuple(roles)
        if not scope or not roles or len(roles) > 32 or len(set(roles)) != len(roles):
            raise ValueError("expected a nonempty scope and 1–32 distinct roles")
        indices = {role: i for i, role in enumerate(roles)}
        rows = [0] * len(roles)
        for observed_scope, winner, loser in observations:
            if observed_scope == scope:
                rows[indices[winner]] |= 1 << indices[loser]
        for k in range(len(rows)):
            for i in range(len(rows)):
                if rows[i] & (1 << k):
                    rows[i] |= rows[k]
        return cls(scope, roles, tuple(rows))

    def winner(self, scope, active):
        """Propose a unique dominating active role, or abstain."""
        active = tuple(active)
        if (scope != self.scope or len(active) != len(set(active))
                or not active or not set(active) <= set(self.roles)):
            return None
        indices = [self.roles.index(role) for role in active]
        mask = sum(1 << i for i in indices)
        # An inconsistent graph is not grounds for an advisory claim.
        if any(row & (1 << i) for i, row in enumerate(self.reach)):
            return None
        candidates = [i for i in indices if (self.reach[i] | (1 << i)) & mask == mask]
        return self.roles[candidates[0]] if len(candidates) == 1 else None
