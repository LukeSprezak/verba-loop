from datetime import UTC, datetime, timedelta

import pytest
from langgraph.types import Interrupt, PregelTask, StateSnapshot

from verba_loop.progress import (
    STALL_AFTER,
    CheckpointView,
    ThreadStatus,
    TimelineStep,
    build_timeline,
    derive_status,
    from_snapshot,
)

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


def views(*nexts: tuple[str, ...]) -> list[CheckpointView]:
    return [
        CheckpointView(created_at=T0 + timedelta(minutes=minute), next=next_nodes, interrupted=False)
        for minute, next_nodes in enumerate(nexts)
    ]


def minute(n: int) -> datetime:
    return T0 + timedelta(minutes=n)


def test_timeline_pairs_next_with_following_checkpoint() -> None:
    timeline = build_timeline(views(("ideate",), ("select_topic",), ("write_draft",)))

    assert timeline == [
        TimelineStep(node="ideate", started_at=minute(0), finished_at=minute(1), version=None, resumed_at=None),
        TimelineStep(node="select_topic", started_at=minute(1), finished_at=minute(2), version=None, resumed_at=None),
        TimelineStep(node="write_draft", started_at=minute(2), finished_at=None, version=1, resumed_at=None),
    ]


def test_timeline_hides_technical_nodes() -> None:
    timeline = build_timeline(views(("__start__",), ("review",), ("save_version",), ("edit",)))

    assert [step.node for step in timeline] == ["review", "edit"]


def test_timeline_closes_last_step_when_finished() -> None:
    timeline = build_timeline(views(("review",), ()))

    assert timeline == [
        TimelineStep(node="review", started_at=minute(0), finished_at=minute(1), version=1, resumed_at=None)
    ]


def test_timeline_marks_steps_restarted_by_a_resume() -> None:
    resumes = [minute(1) + timedelta(seconds=30), minute(3) + timedelta(seconds=10)]

    timeline = build_timeline(views(("write_draft",), ("fact_check",), ("review",), ("edit",)), resumes)

    assert [(step.node, step.resumed_at) for step in timeline] == [
        ("write_draft", None),
        ("fact_check", resumes[0]),
        ("review", None),
        ("edit", resumes[1]),
    ]


def test_timeline_maps_steps_to_draft_versions() -> None:
    timeline = build_timeline(
        views(
            ("write_draft",),
            ("fact_check",),
            ("review",),
            ("save_version",),
            ("edit",),
            ("fact_check",),
            ("review",),
            ("save_version",),
            ("edit",),
        )
    )

    assert [(step.node, step.version) for step in timeline] == [
        ("write_draft", 1),
        ("fact_check", 1),
        ("review", 1),
        ("edit", 2),
        ("fact_check", 2),
        ("review", 2),
        ("edit", 3),
    ]


def test_from_snapshot_detects_interrupt() -> None:
    task = PregelTask(id="t", name="select_topic", path=(), interrupts=(Interrupt(value=[]),))
    snapshot = StateSnapshot(
        values={},
        next=("select_topic",),
        config={},
        metadata=None,
        created_at="2026-12-04T13:00:00+00:00",
        parent_config=None,
        tasks=(task,),
        interrupts=(),
    )

    assert from_snapshot(snapshot) == CheckpointView(created_at=T0, next=("select_topic",), interrupted=True)


@pytest.mark.parametrize(
    ("next_nodes", "interrupted", "executing", "age", "accepted", "expected"),
    [
        (("select_topic",), True, False, STALL_AFTER * 2, False, "waiting_for_topic"),
        (("review",), False, True, STALL_AFTER * 2, False, "running"),
        (("review",), False, False, STALL_AFTER - timedelta(minutes=1), False, "running"),
        (("review",), False, False, STALL_AFTER, False, "stalled"),
        ((), False, False, STALL_AFTER * 2, True, "approved"),
        ((), False, False, STALL_AFTER * 2, False, "revision_limit"),
    ],
)
def test_derive_status(
    next_nodes: tuple[str, ...],
    interrupted: bool,
    executing: bool,
    age: timedelta,
    accepted: bool,
    expected: ThreadStatus,
) -> None:
    last = CheckpointView(created_at=T0, next=next_nodes, interrupted=interrupted)

    assert derive_status(last, executing=executing, accepted=accepted, now=T0 + age) == expected
