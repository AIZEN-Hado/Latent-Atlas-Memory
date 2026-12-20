"""Exact, verified negative evidence. A miss is not an approval."""
import ast
from dataclasses import dataclass

from .store import Evidence, Query, State, Store


@dataclass(frozen=True)
class FailureScope:
    workspace: str
    task: str
    snapshot: str
    check_version: str

    def __post_init__(self):
        if not all((self.workspace, self.task, self.snapshot, self.check_version)):
            raise ValueError("failure scope needs a workspace, task, snapshot, and checker")


def candidate_key(expression: str) -> str:
    """Structural match only; whitespace differences are immaterial."""
    if not isinstance(expression, str) or not expression.strip() or len(expression) > 1024:
        raise ValueError("expected one bounded Python expression")
    return ast.dump(ast.parse(expression.strip(), mode="eval"), include_attributes=False)


def _inputs(scope, expression):
    return (("snapshot", scope.snapshot), ("check_version", scope.check_version),
            ("python_ast", candidate_key(expression)))


def record_failure(store: Store, scope: FailureScope, expression: str, *,
                   event_id: str, access_scope: str) -> None:
    """Trusted caller only, after its checker observed a failure on these inputs."""
    store.record(Evidence(event_id, scope.workspace, "failure:" + scope.task,
                          access_scope, _inputs(scope, expression), "verified failure", True))


def known_failed(store: Store, scope: FailureScope, expression: str) -> bool:
    """Veto only a matching readable, verified failure. Never authorize execution."""
    result = store.recall(Query(scope.workspace, "failure:" + scope.task,
                                _inputs(scope, expression)))
    return result.state is State.APPLICABLE and result.claim == "verified failure"
