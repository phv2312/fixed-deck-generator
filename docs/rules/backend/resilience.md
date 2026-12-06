# Resilience

Each dependency of a service can be slow or unavailable. Design each call to another process for that case. The principle is in [design-principles.md](../common/design-principles.md). The timeout rule for each network call is in [coding-style.md](../python/coding-style.md#async).

The examples omit imports.

## Timeouts

- Set the timeout of each client in the Container, from the settings. Do not use the default of a library. Some libraries wait forever.
- Set a connect timeout and a read timeout. Make the connect timeout short, for example 3 seconds.
- Make the timeout of a call shorter than the timeout of its caller. A request that the client already stopped must not use server resources.
- Set a statement timeout on the database, for example the PostgreSQL `statement_timeout`.
- An LLM call can be slow. Give it its own timeout. When the call can take longer than the HTTP request, run it in a durable workflow engine.

## Retries

Retry only when all of these are true:

- The error is temporary: a network error, a timeout, a status of 429, 502, 503, or 504.
- The operation is idempotent, or it has an idempotency key.
- The caller still waits for the result.

### One layer

Retry at one layer only. Retries at many layers multiply the load on a dependency that already fails.

- Many SDKs retry by default, for example the OpenAI SDK (`max_retries`) and botocore. Use the retry of the SDK, or set it to 0 and use your own. Never use both.
- When the client retries, the service and the endpoint do not retry.
- Put the retry policy in the client of the dependency. Then each caller gets the same policy.

### Policy

- For a client without a built-in retry, use `tenacity`. Do not write a retry loop by hand.
- Use exponential backoff with jitter.
- Stop at a maximum number of attempts and at a maximum total time. The total time must be shorter than the timeout of the caller.
- When the response has a `Retry-After` header, wait that time, up to a cap. This needs a custom `wait` function.
- Log each retry at `warning` level, with the attempt number and the error. Use `before_sleep`.

```python
TRANSIENT = (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError)
RETRY_STATUS = frozenset({429, 502, 503, 504})


def _log_retry(state: RetryCallState) -> None:
    error = state.outcome.exception() if state.outcome else None
    logger.warning(
        "storage_retry_scheduled", attempt=state.attempt_number, error=repr(error)
    )


class StorageClient:
    @retry(
        retry=retry_if_exception_type((*TRANSIENT, TransientStatusError)),
        wait=wait_exponential_jitter(initial=0.2, max=5),
        stop=stop_after_attempt(3) | stop_after_delay(10),
        before_sleep=_log_retry,
        reraise=True,
    )
    async def get(self, key: str) -> bytes:
        """Return the object at ``key``. Retry temporary errors."""
        response = await self._http.get(f"/objects/{key}")
        if response.status_code in RETRY_STATUS:
            raise TransientStatusError(response.status_code)
        response.raise_for_status()
        return response.content
```

## Failure of a dependency

Decide what the caller gets when a dependency fails. Write the decision in the docstring of the service method.

| Case | Do this |
|---|---|
| The dependency is required for the result. | Convert the error into a feature error. The error handler returns 503 with the error body of [api-contract.md](../common/api-contract.md). |
| The dependency adds optional data, for example a thumbnail. | Return the result without the optional data. Log the failure at `warning` level. |
| The dependency is a cache. | Read from the source. A cache failure never fails a request. |

- Do not return a 500 for a dependency failure. A 500 means a defect in the service.
- Use 503 for all failures of a dependency. Do not separate 502 and 504. The client acts the same on each of them.
- Add a `Retry-After` header to a 503 when you know how long the failure lasts.
- Do not hide a failure with an empty result that looks valid. When the caller cannot tell the difference, return an error.

## Isolation

- Give each dependency its own client, its own connection pool, and its own concurrency limit. Then one slow dependency does not use the connections of the others. See [concurrency.md](../python/concurrency.md).
- Add a circuit breaker only when a measurement shows that the calls to a failed dependency harm the service. Write the measurement in the pull request.

## Health checks

- A small service with one replica can expose one `GET /health` that returns 200 when the process runs.
- A service behind a load balancer or an orchestrator exposes two checks:
  - `GET /health/live` returns 200 when the process runs. It does not call a dependency.
  - `GET /health/ready` returns 200 when this replica can serve requests. It returns 503 when it cannot.
- Give each check of `ready` a short timeout, for example 1 second.
- Check in `ready` only what is local to the replica: settings, startup work, its own connection pool. When `ready` checks a shared dependency such as the database, a short failure of the database removes all replicas at the same time. Then the load balancer cannot send any request, not even a 503 with the error body.
- Do not put an optional dependency in `ready`.

## Startup and shutdown

- Fail at startup when a required setting is missing. Do not fail on the first request.
- On shutdown, stop to accept requests, let the running requests finish, then close the Container.

## Tests

- Test each retry policy with a fake transport, for example `httpx.MockTransport`: a temporary error and then a success, and a permanent error that is not retried.
- Test the 503 path of each required dependency.
- Test that the result of an optional dependency is absent when it fails.

## Checklist

- [ ] Does each client have a connect timeout and a read timeout from the settings?
- [ ] Does the retry policy retry only temporary errors of idempotent operations?
- [ ] Does only one layer retry, and is the retry of each SDK on or off on purpose?
- [ ] Is the total retry time shorter than the timeout of the caller?
- [ ] Does a failure of a required dependency return 503, not 500?
- [ ] Does each dependency have its own pool and its own limit?
- [ ] Does each health check call only what is local to the replica?
