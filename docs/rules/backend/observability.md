# Observability

When a request fails, the logs, the metrics, and the traces must tell you why. The principle is in [design-principles.md](../common/design-principles.md). The log rules are in [logging.md](../python/logging.md). The request ID and the access log are in [middleware.md](./middleware.md).

## The three signals

| Signal | Answers | Tool |
|---|---|---|
| Logs | What happened in this request? | structlog, as [logging.md](../python/logging.md) describes. |
| Metrics | How many, how fast, how much, over time? | OpenTelemetry metrics. |
| Traces | Where did the time of this request go, across processes? | OpenTelemetry traces. |

Select the signals for the size of the system:

| System | Signals |
|---|---|
| One small service, one process | Logs and the access log. Add metrics when you need a rate, a percentile, or an alert. |
| A service in production with a latency or a cost target | Logs and metrics. |
| More than one process: services, workers, or a workflow engine | Logs, metrics, and traces. |

## Setup

- Use OpenTelemetry for metrics and traces. Export with OTLP. The backend that stores them is a deployment decision, not a code decision.
- Configure OpenTelemetry one time, at the entry point. Read the standard `OTEL_*` environment variables, for example `OTEL_SERVICE_NAME` and `OTEL_EXPORTER_OTLP_ENDPOINT`. Do not copy them into `Settings`. See [modular-design.md](../python/modular-design.md#settings).
- Do not configure OpenTelemetry in a library module.
- Turn the export off in tests and in local development by default, for example with `OTEL_SDK_DISABLED=true`.

## Traces

- Use the instrumentation packages for FastAPI, httpx, and SQLAlchemy. Do not write a span for each HTTP or SQL call by hand. For an async engine, instrument `engine.sync_engine`.
- Propagate the trace context with the W3C `traceparent` header on each outgoing call. The httpx instrumentation does this.
- Propagate the trace context into background work: put it in the message or the workflow input, and continue it in the worker.
- Add a manual span only for an operation that is slow or important and has no instrumentation.
- Give a span a stable name, for example `report.render`. Put variable values in attributes, not in the name.

```python
tracer = trace.get_tracer(__name__)


class ReportService:
    async def render(self, report_id: UUID) -> bytes:
        """Render the report as a PDF."""
        with tracer.start_as_current_span("report.render") as span:
            span.set_attribute("report.id", str(report_id))
            report = await self._reports.get(report_id)
            span.set_attribute("report.page_count", len(report.pages))
            return await self._renderer.render(report)
```

### Logs and traces

Add the trace id to each log event with a structlog processor. Do not bind it in a middleware. A processor reads the current span at the time of each event, so it does not depend on the order of the middlewares.

```python
def add_trace_context(_: object, __: str, event: EventDict) -> EventDict:
    context = trace.get_current_span().get_span_context()
    if context.is_valid:
        event["trace_id"] = format(context.trace_id, "032x")
        event["span_id"] = format(context.span_id, "016x")
    return event
```

Add the processor to the logging configuration of [logging.md](../python/logging.md).

## Metrics

Record the four golden signals for each service: latency, traffic, errors, and saturation.

- The FastAPI instrumentation records the latency, the traffic, and the status of each request. Do not record them again.
- Use the name of the OpenTelemetry semantic conventions when one exists. For example, an LLM call uses `gen_ai.client.token.usage` and `gen_ai.client.operation.duration`, with the required attributes of the convention, for example `gen_ai.operation.name`, `gen_ai.provider.name`, `gen_ai.request.model`, and `gen_ai.token.type`. The GenAI conventions are still in development. Check the current names when you add them.
- When no convention exists, use a dot-separated name and a unit, for example `report.render.duration` with the unit `s`.
- When the service calls a paid API, record the usage of each call, for example the tokens. Then you can compute the cost per feature.
- Record saturation: the size of each queue, and the number of calls that wait for or hold each limit. An `asyncio.Semaphore` has no public counter. Use an `UpDownCounter` that goes up when a call takes the limit and down when it releases it.
- Keep the cardinality of each attribute low. Use the route template, the model name, or the status. Never use a user id, a resource id, or a URL as a metric attribute. Put those in logs and traces.
- Create each instrument one time, at module level or in the Container. See the global state rule of [coding-style.md](../python/coding-style.md#global-state). Do not create an instrument in each call.

## Alerts

- Alert on symptoms that a user sees: the error rate, the latency at the 95th percentile, and the health checks.
- When the service calls a paid API, alert when the usage of a day is over a limit.
- Do not alert on each error log event. Count errors with a metric, and alert on the rate.
- Give each alert a short runbook: what it means and what to check first.

## Tests

- Test each manual span and each custom metric with the in-memory exporter or reader of the OpenTelemetry SDK.
- Do not test the output of an instrumentation package.

## Checklist

- [ ] Do the signals match the size of the system?
- [ ] When traces are on, do the FastAPI, httpx, and SQLAlchemy instrumentations run?
- [ ] Does each log event carry the request ID, and the `trace_id` when traces are on?
- [ ] Does each metric use a semantic convention name when one exists?
- [ ] Does each call to a paid API record its usage?
- [ ] Is each metric attribute low-cardinality?
- [ ] Does each alert describe a user-visible symptom or a cost limit?
