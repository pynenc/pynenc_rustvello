# Configuration

## Connections

Give the connection to the builder method:

```python
import os

from pynenc import PynencBuilder

app = (
    PynencBuilder()
    .app_id("my_app")
    .rustvello_redis(redis_url=os.environ["REDIS_URL"])
    .thread_runner()
    .build()
)
```

| Setting           | Backend    | Example                                 |
| ----------------- | ---------- | --------------------------------------- |
| `sqlite_db_path`  | SQLite     | `"/var/lib/shop/pynenc.db"`             |
| `redis_url`       | Redis      | `"redis://localhost:6379"`              |
| `postgres_url`    | PostgreSQL | `"postgresql://user:pass@localhost/db"` |
| `mongo_url`       | MongoDB    | `"mongodb://localhost:27017"`           |
| `mongo_db_name`   | MongoDB    | `"pynenc"`                              |
| `rabbitmq_url`    | RabbitMQ   | `"amqp://guest:guest@localhost/"`       |
| `rabbitmq_prefix` | RabbitMQ   | `"my_app"`                              |

The plugin does not read the addresses of the databases from environment
variables by itself. Read them in your code, as above. Only the SQLite path can
also come from `PYNENC__SQLITE_DB_PATH`.

## Everything else

Queues, concurrency, retries, recovery of dead workers and the runner are
pynenc's own settings. The plugin adds none. They can come from the code, a file
or the environment, for example:

```bash
export PYNENC__CONFIGRUNNER__QUEUES=default,reports
```

See the [pynenc documentation](https://docs.pynenc.org).
