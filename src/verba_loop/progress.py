"""Thread progress read from LangGraph checkpoints: the timeline of agent steps and the thread status."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise
from typing import Literal

from langgraph.types import StateSnapshot

ThreadStatus = Literal["waiting_for_topic", "running", "stalled", "approved", "revision_limit"]

STALL_AFTER = timedelta(minutes=5)
_HIDDEN_NODES = frozenset({"__start__", "save_version"})
# The n-th run of a node concerns draft version n + offset: the writer makes v1, the n-th edit makes v(n+1).
_VERSION_OFFSET = {"write_draft": 0, "fact_check": 0, "review": 0, "edit": 1}


@dataclass(frozen=True)
class CheckpointView:
    """The parts of a checkpoint that progress depends on."""

    created_at: datetime
    next: tuple[str, ...]
    interrupted: bool


@dataclass(frozen=True)
class TimelineStep:
    """One node run; `finished_at` is None while it runs or waits for the author.

    `version` is the draft version the step wrote or checked, None for steps before the first draft.
    `resumed_at` is set when the run died during the step and was restarted then.
    """

    node: str
    started_at: datetime
    finished_at: datetime | None
    version: int | None
    resumed_at: datetime | None


def from_snapshot(snapshot: StateSnapshot) -> CheckpointView:
    """Reduce a LangGraph state snapshot to what progress needs."""
    # The graph is always compiled with a checkpointer, so every snapshot has a creation time.
    assert snapshot.created_at is not None
    return CheckpointView(
        created_at=datetime.fromisoformat(snapshot.created_at),
        next=snapshot.next,
        interrupted=any(task.interrupts for task in snapshot.tasks),
    )


def build_timeline(checkpoints: Sequence[CheckpointView], resumes: Sequence[datetime] = ()) -> list[TimelineStep]:
    """List agent steps from checkpoints ordered oldest first.

    The node a checkpoint schedules runs until the next checkpoint is written; the last checkpoint's
    node is still running. Technical nodes are left out. A resume writes no checkpoint, so `resumes`
    tells which step was restarted and when.
    """
    spans: list[tuple[str, datetime, datetime | None]] = [
        (current.next[0], current.created_at, following.created_at)
        for current, following in pairwise(checkpoints)
        if current.next
    ]
    if (last := checkpoints[-1]).next:
        spans.append((last.next[0], last.created_at, None))
    runs: Counter[str] = Counter()
    timeline = []
    for node, started_at, finished_at in spans:
        if node in _HIDDEN_NODES:
            continue
        runs[node] += 1
        offset = _VERSION_OFFSET.get(node)
        version = None if offset is None else runs[node] + offset
        restarts = [r for r in resumes if started_at < r and (finished_at is None or r < finished_at)]
        timeline.append(
            TimelineStep(
                node=node,
                started_at=started_at,
                finished_at=finished_at,
                version=version,
                resumed_at=max(restarts, default=None),
            )
        )
    return timeline


def derive_status(last: CheckpointView, *, executing: bool, accepted: bool, now: datetime) -> ThreadStatus:
    """Derive the thread status from its latest checkpoint.

    Args:
        last: The latest checkpoint of the thread.
        executing: Whether this process is running the thread right now.
        accepted: Whether the final draft was accepted; read only when the thread has finished.
        now: Current time, used to tell a running thread from an abandoned one.
    """
    if last.interrupted:
        return "waiting_for_topic"
    if not last.next:
        return "approved" if accepted else "revision_limit"
    if executing or now - last.created_at < STALL_AFTER:
        return "running"
    return "stalled"
