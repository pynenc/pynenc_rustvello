import pytest
from pynenc_tests.unit.trigger import test_trigger_all_instances as _shared
from pynenc_tests.unit.trigger.all_tests import *  # noqa: F403


@pytest.fixture
def trigger(app_instance):  # type: ignore[no-untyped-def]
    """The trigger of the parametrized app, with the shared ``add`` task bound to it.

    ``all_tests`` star-imports three modules that each define a ``trigger``
    fixture; the last one wins and does not bind ``add`` to the app, so
    ``test_report_task_status`` stored its invocation in another app. This
    fixture is the one of ``test_trigger_all_instances`` and also serves the
    monitoring and auto-purge tests.
    """
    _shared.add.app = app_instance
    return app_instance.trigger
