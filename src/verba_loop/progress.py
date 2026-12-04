"""Thread progress read from LangGraph checkpoints: the timeline of agent steps and the thread status."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise
from typing import Literal

from langgraph.types import StateSnapshot

ThreadStatus = Literal["waiting_for_topic", "running", "stalled", "approved", "revision_limit"]

STALL_AFTER = timedelta(minutes=5)
_HIDDEN_NODES = frozenset({"__start__", "save_version"})


@dataclass(frozen=True)
class CheckpointView:
    """The parts of a checkpoint that progress depends on."""

    created_at: datetime
    next: tuple[str, ...]
    interrupted: bool


@dataclass(frozen=True)
class TimelineStep:
    """One node run; `finished_at` is None while it runs or waits for the author."""

    node: str
    started_at: datetime
    finished_at: datetime | None


def from_snapshot(snapshot: StateSnapshot) -> CheckpointView:
    """Reduce a LangGraph state snapshot to what progress needs."""
    # The graph is always compiled with a checkpointer, so every snapshot has a creation time.
    assert snapshot.created_at is not None
    return CheckpointView(
        created_at=datetime.fromisoformat(snapshot.created_at),
        next=snapshot.next,
        interrupted=any(task.interrupts for task in snapshot.tasks),
    )


def build_timeline(checkpoints: Sequence[CheckpointView]) -> list[TimelineStep]:
    """List agent steps from checkpoints ordered oldest first.

    The node a checkpoint schedules runs until the next checkpoint is written; the last checkpoint's
    node is still running. Technical nodes are left out.
    """
    closed = [
        TimelineStep(node=current.next[0], started_at=current.created_at, finished_at=following.created_at)
        for current, following in pairwise(checkpoints)
        if current.next
    ]
    last = checkpoints[-1]
    running = [TimelineStep(node=last.next[0], started_at=last.created_at, finished_at=None)] if last.next else []
    return [step for step in closed + running if step.node not in _HIDDEN_NODES]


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
