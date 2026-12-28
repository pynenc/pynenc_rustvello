# Installation

## Requirements

- Python ≥ 3.12
- [pynenc](https://github.com/pynenc/pynenc) 0.4.0 or newer
- [rustvello](https://github.com/pynenc/rustvello) 0.12 to 0.20

## Install

```bash
pip install pynenc-rustvello
```

On most platforms a pre-built `rustvello` wheel is available. For source
builds a Rust toolchain (via [rustup](https://rustup.rs)) is required.

## Quick Start

```python
from pynenc import PynencBuilder

# All-in-memory Rust backend (fastest for testing)
app = PynencBuilder().app_id("my_app").rustvello_mem().build()

# SQLite Rust backend (persistent, zero-config)
app = PynencBuilder().app_id("my_app").rustvello_sqlite().build()

# Redis Rust backend (production)
app = (
    PynencBuilder()
    .app_id("my_app")
    .rustvello_redis(redis_url="redis://localhost:6379")
    .thread_runner()
    .build()
)
```

## Builder Methods

### Full-Stack Methods

Set **all** backend components to the same storage engine in one call.

| Method                                                      | Parameters                                                                    | Description                                |
| ----------------------------------------------------------- | ----------------------------------------------------------------------------- | ------------------------------------------ |
| `.rustvello(backend, native, **kw)`                         | `backend`: str, `native`: bool = True                                         | Generic entry point                        |
| `.rustvello_mem(native)`                                    | `native`: bool = True                                                         | All components in-memory                   |
| `.rustvello_sqlite(sqlite_db_path, native, **kw)`           | `sqlite_db_path`: str \| None, `native`: bool = True                          | All components on SQLite                   |
| `.rustvello_redis(redis_url, native, **kw)`                 | `redis_url`: str \| None, `native`: bool = True                               | All components on Redis                    |
| `.rustvello_postgres(postgres_url, native, **kw)`           | `postgres_url`: str \| None, `native`: bool = True                            | All components on Postgres                 |
| `.rustvello_mongo(mongo_url, mongo_db_name, native, **kw)`  | `mongo_url`: str \| None, `mongo_db_name`: str \| None, `native`: bool = True | All on MongoDB                             |
| `.rustvello_mongo3(mongo_url, mongo_db_name, native, **kw)` | same as `.rustvello_mongo`                                                    | All on MongoDB 3.6+ legacy                 |

The `native` parameter controls orchestrator mode. See
{doc}`architecture` for details on native vs delegated orchestration.

### Per-Component Methods

Set individual backend components for **mixing backends** across storage
engines. Existing per-component selections are preserved.

| Method                                                            | Description                    |
| ----------------------------------------------------------------- | ------------------------------ |
| `.rustvello_redis_broker(redis_url, **kw)`                        | Redis-backed broker only       |
| `.rustvello_redis_orchestrator(redis_url, native, **kw)`          | Redis-backed orchestrator      |
| `.rustvello_redis_state(redis_url, **kw)`                         | Redis-backed state backend     |
| `.rustvello_redis_trigger(redis_url, **kw)`                       | Redis-backed trigger           |
| `.rustvello_redis_cds(redis_url, **kw)`                           | Redis-backed client data store |
| `.rustvello_postgres_state(postgres_url, **kw)`                   | Postgres-backed state backend  |
| `.rustvello_postgres_orchestrator(postgres_url, native, **kw)`    | Postgres-backed orchestrator   |
| `.rustvello_rabbitmq_broker(rabbitmq_url, rabbitmq_prefix, **kw)` | RabbitMQ-backed broker         |

## Mixing Backends

The queue, the statuses and the results change together, so they must be in the
same database. The exception is RabbitMQ: it can be the queue next to MongoDB, or
next to the in-memory backend for tests. Rustvello refuses other mixes of the three.

```python
app = (
    PynencBuilder()
    .app_id("my_app")
    .rustvello_mongo(mongo_url="mongodb://localhost:27017")
    .rustvello_rabbitmq_broker(rabbitmq_url="amqp://guest:guest@localhost/")
    .thread_runner()
    .build()
)
```

A component of plain pynenc, for example its in-memory client data store, can
also stand beside the Rust ones. The orchestrator then coordinates in Python.

## Settings

See {doc}`configuration`.
