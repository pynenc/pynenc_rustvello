"""The native orchestrator hands over to pynenc's Python coordination when it must."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
import rustvello.rustvello as rv
from pynenc import PynencBuilder
from pynenc.exceptions import (
    InvocationStatusOwnershipError,
    InvocationStatusTransitionError,
)
from pynenc.invocation import InvocationStatus
from pynenc.runner.runner_context import RunnerContext
from pynenc_tests.conftest import MockPynenc

if TYPE_CHECKING:
    from collections.abc import Callable

    from pynenc import Pynenc
    from pynenc.invocation import DistributedInvocation

mock_app = MockPynenc()
WORKER = RunnerContext(runner_cls="TestRunner", runner_id="worker-1")


@mock_app.task(max_retries=2)
def add(x: int, y: int) -> int:
    return x + y


class _Raises:
    """Stands in for the composed Rust app; every call raises the given error."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    def __getattr__(self, name: str) -> Callable[..., Any]:
        def call(*_args: Any, **_kwargs: Any) -> Any:
            raise self.error

        return call


def _running(app: Pynenc) -> DistributedInvocation:
    """One invocation of ``add``, taken from the queue and started by ``WORKER``."""
    add.app = app
    app.tasks[add.task_id] = add
    add(1, 2)
    (invocation,) = app.orchestrator.get_invocations_to_run(1, WORKER)
    app.orchestrator.set_invocation_status(
        invocation.invocation_id, InvocationStatus.RUNNING, WORKER
    )
    return invocation


def _status(app: Pynenc, invocation: DistributedInvocation) -> InvocationStatus:
    return app.orchestrator.get_invocation_status(invocation.invocation_id)


@pytest.mark.parametrize(
    "component, python_class",
    [
        ("broker_cls", "MemBroker"),
        ("state_backend_cls", "MemStateBackend"),
        ("trigger_cls", "MemTrigger"),
        ("client_data_store_cls", "MemClientDataStore"),
    ],
)
def test_one_pure_python_component_runs_a_task(
    component: str, python_class: str
) -> None:
    builder = PynencBuilder().app_id(f"mixed_{component}").rustvello_mem()
    builder._config[component] = python_class
    app = builder.build()

    invocation = _running(app)
    app.orchestrator.set_invocation_result(invocation, 3, WORKER)

    assert app.orchestrator._native_unavailable
    assert _status(app, invocation) == InvocationStatus.SUCCESS
    assert app.state_backend.get_result(invocation.invocation_id) == 3


def test_backends_that_rust_cannot_compose(
    app_instance: Pynenc, monkeypatch: pytest.MonkeyPatch
) -> None:
    import rustvello

    monkeypatch.setattr(rustvello, "Rustvello", _RefusesToCompose)
    invocation = _running(app_instance)
    app_instance.orchestrator.set_invocation_result(invocation, 3, WORKER)

    assert app_instance.orchestrator._native_unavailable
    assert app_instance.state_backend.get_result(invocation.invocation_id) == 3


class _RefusesToCompose:
    @staticmethod
    def from_backends(*_args: Any) -> Any:
        raise TypeError("unknown broker class")


def _finish(app: Pynenc, invocation: DistributedInvocation) -> None:
    app.orchestrator.set_invocation_result(invocation, 3, WORKER)


def _fail(app: Pynenc, invocation: DistributedInvocation) -> None:
    app.orchestrator.set_invocation_exception(invocation, ValueError("no"), WORKER)


def _retry(app: Pynenc, invocation: DistributedInvocation) -> None:
    app.orchestrator.set_invocation_retry(invocation, ValueError("again"), WORKER)


def _change_status(app: Pynenc, invocation: DistributedInvocation) -> None:
    app.orchestrator.set_invocation_status(
        invocation.invocation_id, InvocationStatus.PAUSED, WORKER
    )


@pytest.mark.parametrize(
    "action, expected",
    [
        (_finish, InvocationStatus.SUCCESS),
        (_fail, InvocationStatus.FAILED),
        (_retry, InvocationStatus.RETRY),
        (_change_status, InvocationStatus.PAUSED),
    ],
)
def test_refused_configuration_switches_to_python_for_good(
    app_instance: Pynenc,
    action: Callable[[Pynenc, DistributedInvocation], None],
    expected: InvocationStatus,
) -> None:
    invocation = _running(app_instance)
    orchestrator = app_instance.orchestrator
    orchestrator._rust_app = _Raises(rv.ConfigurationError("mixed backends"))

    action(app_instance, invocation)

    assert _status(app_instance, invocation) == expected
    assert orchestrator._native_unavailable
    assert orchestrator._rust_app is None


def test_failure_keeps_its_exception_after_the_switch(app_instance: Pynenc) -> None:
    invocation = _running(app_instance)
    app_instance.orchestrator._rust_app = _Raises(rv.ConfigurationError("mixed"))
    _fail(app_instance, invocation)
    error = app_instance.state_backend.get_exception(invocation.invocation_id)
    assert isinstance(error, ValueError)
    assert str(error) == "no"


@pytest.mark.parametrize("switch", [False, True], ids=["native", "python"])
def test_retry_goes_back_to_the_queue(app_instance: Pynenc, switch: bool) -> None:
    invocation = _running(app_instance)
    if switch:
        app_instance.orchestrator._disable_native(RuntimeError("test"))
    _retry(app_instance, invocation)

    assert (
        app_instance.orchestrator.get_invocation_retries(invocation.invocation_id) == 1
    )
    assert app_instance.broker.retrieve_invocation() == invocation.invocation_id


def _taken(app: Pynenc) -> DistributedInvocation:
    """One invocation of ``add``, taken from the queue and not started."""
    add.app = app
    app.tasks[add.task_id] = add
    add(1, 2)
    (invocation,) = app.orchestrator.get_invocations_to_run(1, WORKER)
    return invocation


@pytest.mark.parametrize("refused", [False, True], ids=["native", "refused"])
def test_reroute_goes_back_to_the_queue(app_instance: Pynenc, refused: bool) -> None:
    invocation = _taken(app_instance)
    orchestrator = app_instance.orchestrator
    if refused:
        assert orchestrator._ensure_rust_app()
        orchestrator._rust_app = _Raises(rv.ConfigurationError("mixed"))

    orchestrator.reroute_invocations({invocation.invocation_id}, WORKER)

    assert _status(app_instance, invocation) == InvocationStatus.REROUTED
    assert app_instance.broker.retrieve_invocation() == invocation.invocation_id
    assert orchestrator._native_unavailable == refused


@pytest.mark.parametrize("action", ["retry", "reroute"])
def test_a_task_unknown_to_rust_still_goes_back_to_the_queue(
    app_instance: Pynenc, action: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    orchestrator = app_instance.orchestrator
    monkeypatch.setattr(orchestrator, "_ensure_task_registered", lambda _task: None)
    if action == "retry":
        invocation = _running(app_instance)
        _retry(app_instance, invocation)
        expected = InvocationStatus.RETRY
    else:
        invocation = _taken(app_instance)
        orchestrator.reroute_invocations({invocation.invocation_id}, WORKER)
        expected = InvocationStatus.REROUTED

    assert _status(app_instance, invocation) == expected
    assert app_instance.broker.retrieve_invocation() == invocation.invocation_id
    assert app_instance.broker.retrieve_invocation() is None
    assert not orchestrator._native_unavailable


def test_another_worker_cannot_finish_the_run(app_instance: Pynenc) -> None:
    invocation = _running(app_instance)
    other = RunnerContext(runner_cls="TestRunner", runner_id="worker-2")
    with pytest.raises(InvocationStatusOwnershipError) as raised:
        app_instance.orchestrator.set_invocation_status(
            invocation.invocation_id, InvocationStatus.SUCCESS, other
        )
    assert raised.value.current_owner == "worker-1"
    assert raised.value.attempted_owner == "worker-2"
    assert _status(app_instance, invocation) == InvocationStatus.RUNNING


def test_a_finished_run_cannot_start_again(app_instance: Pynenc) -> None:
    invocation = _running(app_instance)
    _finish(app_instance, invocation)
    with pytest.raises(InvocationStatusTransitionError) as raised:
        app_instance.orchestrator.set_invocation_status(
            invocation.invocation_id, InvocationStatus.RUNNING, WORKER
        )
    assert raised.value.from_status == InvocationStatus.SUCCESS
    assert _status(app_instance, invocation) == InvocationStatus.SUCCESS
