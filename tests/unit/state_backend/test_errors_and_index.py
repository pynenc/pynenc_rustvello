"""Errors that come from Rust, and the index of runs started by an event."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from pynenc.call import Call
from pynenc.exceptions import InvocationNotFoundError, StateBackendError
from pynenc.invocation import DistributedInvocation
from pynenc_tests.conftest import MockPynenc

if TYPE_CHECKING:
    from pynenc import Pynenc

mock_app = MockPynenc()


@mock_app.task
def noop() -> None: ...


class _Broken:
    """The Rust store, with one method that raises."""

    def __init__(self, inner: Any, method: str) -> None:
        self._inner, self._method = inner, method

    def __getattr__(self, name: str) -> Any:
        if name == self._method:
            return self._fail
        return getattr(self._inner, name)

    def _fail(self, *_args: Any) -> Any:
        raise RuntimeError("connection lost")


def _stored(app: Pynenc) -> DistributedInvocation:
    noop.app = app
    app.tasks[noop.task_id] = noop
    invocation = DistributedInvocation.isolated(Call(noop))
    app.state_backend.upsert_invocations([invocation])
    return invocation


def test_an_unknown_run_is_not_found(app_instance: Pynenc) -> None:
    with pytest.raises(InvocationNotFoundError):
        app_instance.state_backend.get_invocation("no-such-run")


@pytest.mark.parametrize("method", ["get_invocation", "get_call"])
def test_a_lost_connection_is_not_reported_as_not_found(
    app_instance: Pynenc, method: str
) -> None:
    invocation = _stored(app_instance)
    backend = app_instance.state_backend
    backend._rust = _Broken(backend._rust, method)
    with pytest.raises(StateBackendError, match="connection lost") as raised:
        backend.get_invocation(invocation.invocation_id)
    assert not isinstance(raised.value, InvocationNotFoundError)


@pytest.mark.parametrize(
    "error_type, expected",
    [
        ("ValueError", ValueError),
        ("shop.PaymentError", Exception),
        ("print", Exception),
    ],
)
def test_an_error_stored_by_rust_can_be_raised(
    app_instance: Pynenc, error_type: str, expected: type[Exception]
) -> None:
    invocation = _stored(app_instance)
    backend = app_instance.state_backend
    backend._rust.store_error(str(invocation.invocation_id), error_type, "no", None)
    error = backend.get_exception(invocation.invocation_id)
    assert type(error) is expected
    assert str(error) == "no"


def test_no_error_stored(app_instance: Pynenc) -> None:
    invocation = _stored(app_instance)
    with pytest.raises(KeyError, match="No exception"):
        app_instance.state_backend.get_exception(invocation.invocation_id)
