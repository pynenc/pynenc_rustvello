"""Records of the service that only one worker runs at a time (recovery, triggers)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from pynenc.orchestrator.atomic_service import (
    AtomicServiceExecutionStatus,
    AtomicServiceRun,
)

if TYPE_CHECKING:
    from pynenc import Pynenc

NOW = datetime.now(UTC)


def _run(runner_id: str, run_id: str) -> AtomicServiceRun:
    return AtomicServiceRun(runner_id=runner_id, atomic_service_run_id=run_id)


def _all(app: Pynenc, **filters: object) -> list:
    return app.orchestrator.get_atomic_service_executions_in_timerange(
        NOW - timedelta(days=1), NOW + timedelta(days=1), **filters
    )


def test_a_second_worker_is_blocked_while_one_runs(app_instance: Pynenc) -> None:
    orchestrator = app_instance.orchestrator
    assert orchestrator.record_atomic_service_execution_start(_run("w1", "a"), NOW)
    assert not orchestrator.record_atomic_service_execution_start(
        _run("w2", "b"), NOW + timedelta(seconds=1)
    )

    assert [e.runner_id for e in orchestrator.get_active_atomic_service_executions()]
    (blocked,) = _all(app_instance, runner_id="w2")
    assert blocked.status == AtomicServiceExecutionStatus.BLOCKED
    assert blocked.reason == "prior_running:a runner:w1"


def test_the_next_worker_starts_after_the_first_ends(app_instance: Pynenc) -> None:
    orchestrator = app_instance.orchestrator
    first = _run("w1", "a")
    orchestrator.record_atomic_service_execution_start(first, NOW)
    orchestrator.finalize_atomic_service_execution(
        first, NOW + timedelta(seconds=5), AtomicServiceExecutionStatus.COMPLETED
    )

    assert orchestrator.get_active_atomic_service_executions() == []
    assert orchestrator.record_atomic_service_execution_start(
        _run("w2", "b"), NOW + timedelta(seconds=6)
    )
    (window,) = orchestrator.get_atomic_service_timeline()
    assert window["runner_id"] == "w1"
    assert window["end_time"] - window["start_time"] == 5


def test_a_second_end_changes_nothing(app_instance: Pynenc) -> None:
    orchestrator = app_instance.orchestrator
    run = _run("w1", "a")
    orchestrator.record_atomic_service_execution_start(run, NOW)
    for seconds, status in (
        (5, AtomicServiceExecutionStatus.COMPLETED),
        (9, AtomicServiceExecutionStatus.ABANDONED),
    ):
        orchestrator.finalize_atomic_service_execution(
            run, NOW + timedelta(seconds=seconds), status
        )
    (record,) = _all(app_instance)
    assert record.status == AtomicServiceExecutionStatus.COMPLETED
    assert record.end_time == NOW + timedelta(seconds=5)


def test_an_end_without_a_start_is_kept(app_instance: Pynenc) -> None:
    app_instance.orchestrator.finalize_atomic_service_execution(
        _run("w1", "a"), NOW, AtomicServiceExecutionStatus.ABANDONED, "restarted"
    )
    (record,) = _all(app_instance)
    assert (record.start_time, record.end_time) == (NOW, NOW)
    assert record.reason == "restarted"


def test_filters_and_limit(app_instance: Pynenc) -> None:
    orchestrator = app_instance.orchestrator
    for number, length in enumerate((1, 10, 20)):
        run = _run(f"w{number}", f"run-{number}")
        start = NOW + timedelta(minutes=number)
        orchestrator.record_atomic_service_execution_start(run, start)
        orchestrator.finalize_atomic_service_execution(
            run,
            start + timedelta(seconds=length),
            AtomicServiceExecutionStatus.COMPLETED,
        )
    assert [e.runner_id for e in _all(app_instance)] == ["w2", "w1", "w0"]
    assert [e.runner_id for e in _all(app_instance, min_duration_seconds=10)] == [
        "w2",
        "w1",
    ]
    assert [e.runner_id for e in _all(app_instance, limit=1)] == ["w2"]


def test_old_records_go_and_running_ones_stay(app_instance: Pynenc) -> None:
    orchestrator = app_instance.orchestrator
    long_ago = NOW - timedelta(days=365)
    old = _run("w1", "old")
    orchestrator.record_atomic_service_execution_start(old, long_ago)
    assert orchestrator.purge_atomic_service_executions() == 0

    app_instance.conf.atomic_service_execution_retention_minutes = 0
    orchestrator.finalize_atomic_service_execution(
        old, long_ago, AtomicServiceExecutionStatus.COMPLETED
    )
    app_instance.conf.atomic_service_execution_retention_minutes = 60
    assert orchestrator.purge_atomic_service_executions() == 1


def test_only_the_newest_records_are_kept(app_instance: Pynenc) -> None:
    app_instance.conf.atomic_service_execution_max_records = 2
    for number in range(4):
        app_instance.orchestrator.finalize_atomic_service_execution(
            _run("w1", f"run-{number}"),
            NOW + timedelta(seconds=number),
            AtomicServiceExecutionStatus.COMPLETED,
        )
    assert [e.atomic_service_run_id for e in _all(app_instance)] == ["run-3", "run-2"]


def test_the_rust_timeline_takes_dates_and_seconds(app_instance: Pynenc) -> None:
    orchestrator = app_instance.orchestrator
    orchestrator.record_atomic_service_execution("w1", NOW, NOW + timedelta(seconds=2))
    orchestrator.record_atomic_service_execution("w2", 100, 103.5)
    lengths = {
        window["runner_id"]: window["end_time"] - window["start_time"]
        for window in orchestrator.get_atomic_service_timeline()
    }
    assert lengths["w1"] == 2
    assert lengths["w2"] == 3.5
