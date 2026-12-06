# Backend rules

These rules build on the [Python rules](../python/README.md).

| Rule | Apply it when |
|---|---|
| [layers.md](./layers.md) | You add a feature, or you change the layout or the layer direction. |
| [fastapi.md](./fastapi.md) | You write an HTTP application: endpoints, dependencies, payloads, or errors. |
| [errors.md](./errors.md) | You add an error class, or you change the error handlers. |
| [middleware.md](./middleware.md) | You add a middleware, an access log, or background work. |
| [openapi.md](./openapi.md) | You write Swagger descriptions, examples, or response documentation. |
| [streaming.md](./streaming.md) | You write an endpoint that streams events with server-sent events. |
| [sql.md](./sql.md) | You write ORM tables, SQL repositories, sessions, transactions, or migrations. |
| [nosql/](./nosql/README.md) | You write MongoDB documents, repositories, indexes, or schema changes. |
| [resilience.md](./resilience.md) | You call another process, add a retry, or add a health check. |
| [security.md](./security.md) | You accept input, add a secret or a setting, or give a permission. |
| [observability.md](./observability.md) | You add a trace, a metric, or an alert, or you configure telemetry. |

These rules are for Python services. A service in another language needs its own area.

This topic is not covered yet: a general rule for idempotency of an endpoint. Pagination for a database is in [sql.md](./sql.md#sort-filter-and-pagination) and [nosql/queries.md](./nosql/queries.md#sort-filter-and-pagination). The contract for lists is in [../common/api-contract.md](../common/api-contract.md).

## Checks

Run the checks of the [Python rules](../python/README.md). Also check these items:

- The import-linter contracts of [layers.md](./layers.md) pass.
- Each feature router has a documentation test. See [fastapi.md](./fastapi.md).
