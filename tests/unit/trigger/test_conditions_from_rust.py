"""Conditions read back from Rust's JSON keep their meaning."""

from __future__ import annotations

import json

import pytest
from pynenc.invocation import InvocationStatus
from pynenc.trigger.conditions import (
    CronCondition,
    EventCondition,
    ExceptionCondition,
    ResultCondition,
    StatusCondition,
)

from pynenc_rustvello.trigger import _context_to_rust_json, _reconstruct_condition

TASK = {"language": "python", "module": "shop", "name": "bill"}


def _read(kind: str, **fields: object) -> object:
    return _reconstruct_condition(json.dumps({kind: fields}))


def test_status() -> None:
    condition = _read("Status", task_id=TASK, statuses=["Success", "Failed"])
    assert isinstance(condition, StatusCondition)
    assert condition.task_id.key == "shop.bill"
    assert set(condition.statuses) == {
        InvocationStatus.SUCCESS,
        InvocationStatus.FAILED,
    }


def test_result_keeps_its_argument_filter() -> None:
    condition = _read("Result", task_id=TASK, argument_filter={"country": "ES"})
    assert isinstance(condition, ResultCondition)
    assert condition.arguments_filter.filter_arguments({"country": "ES"})
    assert not condition.arguments_filter.filter_arguments({"country": "FR"})


def test_exception() -> None:
    condition = _read("Exception", task_id=TASK, exception_types=["ValueError"])
    assert isinstance(condition, ExceptionCondition)
    assert condition.exception_types == ["ValueError"]


def test_cron_and_event() -> None:
    cron = _read("Cron", cron_expression="0 2 * * *", min_interval_seconds=30)
    assert isinstance(cron, CronCondition)
    assert (cron.cron_expression, cron.min_interval_seconds) == ("0 2 * * *", 30)
    event = _read("Event", event_code="order.paid")
    assert isinstance(event, EventCondition)
    assert event.event_code == "order.paid"


def test_unknown_kinds_are_refused() -> None:
    with pytest.raises(ValueError, match="Unknown Rust condition"):
        _read("Moon", phase="full")
    with pytest.raises(TypeError, match="Unknown context type"):
        _context_to_rust_json(object())  # type: ignore[arg-type]
