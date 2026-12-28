"""Builder methods: whole stacks, single components, and what they refuse."""

from __future__ import annotations

import sys

import pytest
from pynenc import PynencBuilder

URL = "redis://db.example.org:6379"
PG_URL = "postgresql://db.example.org/shop"


@pytest.mark.parametrize(
    "method, setting, url, prefix",
    [
        ("rustvello_redis", "redis_url", URL, "RustRedis"),
        ("rustvello_postgres", "postgres_url", PG_URL, "RustPostgres"),
        ("rustvello_mongo", "mongo_url", "mongodb://db.example.org", "RustMongo"),
    ],
)
def test_a_whole_stack_uses_one_database(
    method: str, setting: str, url: str, prefix: str
) -> None:
    config = getattr(PynencBuilder(), method)(url)._config
    classes = {key: value for key, value in config.items() if key.endswith("_cls")}
    assert config[setting] == url
    assert len(classes) == 5
    assert all(name.startswith(prefix) for name in classes.values())


@pytest.mark.parametrize(
    "method, component, class_name",
    [
        ("rustvello_redis_broker", "broker_cls", "RustRedisBroker"),
        ("rustvello_redis_state", "state_backend_cls", "RustRedisStateBackend"),
        ("rustvello_redis_trigger", "trigger_cls", "RustRedisTrigger"),
        ("rustvello_redis_cds", "client_data_store_cls", "RustRedisClientDataStore"),
        (
            "rustvello_redis_orchestrator",
            "orchestrator_cls",
            "RustRedisNativeOrchestrator",
        ),
        ("rustvello_postgres_state", "state_backend_cls", "RustPostgresStateBackend"),
        (
            "rustvello_postgres_orchestrator",
            "orchestrator_cls",
            "RustPostgresNativeOrchestrator",
        ),
    ],
)
def test_a_component_method_changes_one_component(
    method: str, component: str, class_name: str
) -> None:
    setting, url = ("redis_url", URL) if "redis" in method else ("postgres_url", PG_URL)
    before = dict(PynencBuilder().rustvello_mem()._config)
    after = getattr(PynencBuilder().rustvello_mem(), method)(url)._config
    changed = {key: after[key] for key in after if after[key] != before.get(key)}
    assert changed == {component: class_name, setting: url}


@pytest.mark.parametrize("database", ["redis", "postgres"])
def test_python_coordination_can_be_chosen(database: str) -> None:
    method = getattr(PynencBuilder(), f"rustvello_{database}_orchestrator")
    name = method(native=False)._config["orchestrator_cls"]
    assert name == f"Rust{database.capitalize()}Orchestrator"


def test_memory_is_another_name_for_mem() -> None:
    config = PynencBuilder().rustvello(backend="memory")._config
    assert config["broker_cls"] == "RustMemBroker"


def test_an_unknown_backend_names_the_known_ones() -> None:
    with pytest.raises(ValueError, match="'oracle'.*mongo, mongo3, postgres"):
        PynencBuilder().rustvello(backend="oracle")


def test_a_missing_rustvello_says_what_to_install(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "rustvello.rustvello", None)
    with pytest.raises(ImportError, match="requires the rustvello package"):
        PynencBuilder().rustvello_mem()


@pytest.mark.parametrize(
    "backend, setting",
    [
        ("postgres", "postgres_url"),
        ("redis", "redis_url"),
        ("mongo", "mongo_url"),
        ("mongo3", "mongo_url"),
    ],
)
def test_a_missing_address_is_named(backend: str, setting: str) -> None:
    app = PynencBuilder().app_id(f"no_url_{backend}").rustvello(backend).build()
    with pytest.raises(ValueError, match=f"{setting} must be configured"):
        _ = app.broker
