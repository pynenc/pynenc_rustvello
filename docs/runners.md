# Runners

`pynenc-rustvello` stores the work in Rust. Your tasks run on
[pynenc's own runners](https://docs.pynenc.org), as with any other plugin, and
the plugin works with all of them.

## Choose a runner

| Builder method                 | How tasks run                                      |
| ------------------------------ | -------------------------------------------------- |
| `.thread_runner()`             | Threads in one process                             |
| `.multi_thread_runner()`       | Several processes, each with threads               |
| `.process_runner()`            | One new process per task                           |
| `.persistent_process_runner()` | A fixed number of processes that stay alive        |

```python
from pynenc import PynencBuilder

app = (
    PynencBuilder()
    .app_id("app")
    .rustvello_redis(redis_url="redis://localhost:6379")
    .thread_runner()
    .build()
)
```

The in-memory backend lives in one process, so it needs `.thread_runner()`.

## Start a worker

With the app in `tasks.py`:

```bash
pynenc --app tasks.app runner start
```

## Tasks that Rust runs

To run the tasks themselves in Rust, or Python and Rust tasks on one queue, use
[Rustvello](https://rustvello.readthedocs.io) directly.
