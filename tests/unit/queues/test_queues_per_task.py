"""Broker calls that name the task: each task has its own place in a queue."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from pynenc.identifiers.invocation_id import InvocationId
from pynenc.identifiers.task_id import TaskId

if TYPE_CHECKING:
    from pynenc import Pynenc

MAIL = TaskId(module="shop", func_name="mail")
BILL = TaskId(module="shop", func_name="bill")


def _ids(count: int) -> list[InvocationId]:
    return [InvocationId(str(uuid.uuid4())) for _ in range(count)]


def test_each_task_gets_only_its_own_runs(app_instance: Pynenc) -> None:
    broker = app_instance.broker
    mails, (bill,) = _ids(2), _ids(1)
    broker.route_invocations_for_task(mails, MAIL)
    broker.route_invocation_for_task(bill, BILL)

    assert broker.count_invocations_for_task(MAIL) == 2
    assert broker.count_invocations_for_task(BILL) == 1
    assert broker.retrieve_invocation_for_task(BILL) == bill
    assert broker.retrieve_invocation_for_task(BILL) is None
    assert broker.retrieve_invocation_for_task(MAIL) in mails


def test_purging_one_task_leaves_the_others(app_instance: Pynenc) -> None:
    broker = app_instance.broker
    broker.route_invocations_for_task(_ids(2), MAIL)
    broker.route_invocations_for_task(_ids(1), BILL)
    broker.purge_task(MAIL)
    assert broker.count_invocations_for_task(MAIL) == 0
    assert broker.count_invocations_for_task(BILL) == 1


def test_python_runs_are_not_given_to_rust(app_instance: Pynenc) -> None:
    broker = app_instance.broker
    (mail,) = _ids(1)
    broker.route_invocation_for_task(mail, MAIL)
    assert broker.retrieve_invocation_for_language("rust") is None
    assert broker.retrieve_invocation_for_language("python") == mail
