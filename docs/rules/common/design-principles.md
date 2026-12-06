# Design Principles

Use these principles when you design a feature, a module, or a service. They tell you which questions to ask. The rule files of each area tell you how to do it.

## Priority

Correctness comes first. A design that gives a wrong result is not a design. The other principles are in this order:

1. Security by design
2. Maintainability and evolvability
3. Resilience
4. Observability
5. Cost efficiency
6. Performance and scalability

The order is a default tie-breaker. Use it when two principles conflict and you have no better reason. When you break the order, write the reason in the pull request.

Do not add a cache, a queue, a circuit breaker, a worker pool, or a new service without a measured need. Write the measurement or the reason in the pull request.

## Principles

### 1. Security by design

Add security when you design the feature. Do not add it later.

- Validate each input at the boundary of the system. Reject input that is not valid.
- Give each process, user, and credential only the permissions that it needs.
- Keep secrets out of code, logs, and version control. Load them from the environment.
- Encrypt data in transit. Encrypt secrets and personal data at rest.

Ask: "What can a bad input or a stolen credential do here?"

### 2. Maintainability and evolvability

Make the code easy to read, test, and change.

- Give each module one responsibility.
- Keep the public interface of a module small.
- Keep the dependencies between modules few and explicit. Depend on an interface, not on an implementation. Give each dependency to a module from the outside.
- Use events between modules only when the sender must not know the receiver.
- Keep each contract backward compatible. A breaking API change needs a new version. See [api-contract.md](./api-contract.md#versions). A change to stored data needs a migration.
- Prefer the simplest design that solves the current problem.

Ask: "Can a new engineer change this safely in one day? Can I replace this dependency without a change to its callers?"

### 3. Resilience

Design for failure. Each dependency can be slow or unavailable.

- Give each call to another process a timeout.
- Retry only errors that are temporary. Retry only operations that are idempotent. Use backoff with a limit.
- Decide what the user sees when a dependency fails: an error, a fallback, or partial data.
- Do not let one slow dependency block all requests.

Ask: "What happens when this dependency is down for five minutes?"

### 4. Observability

Make each failure easy to find and explain.

- Write structured logs. Each log event carries the id of its request or its job.
- When the system has more than one process, propagate one trace id across them.
- Record a metric for each operation that has a cost or a latency target.
- Alert on symptoms that a user sees, not on each internal error.

Ask: "When this fails at night, which log or metric tells us why?"

### 5. Cost efficiency

Use resources only when you need them.

- Do not add infrastructure for load that you do not have.
- Prefer a managed service to a service that you operate, when the cost is similar.
- Know the cost of each call to a paid service, for example an LLM. Limit the calls.

Ask: "What does this cost per month at the current load?"

### 6. Performance and scalability

Make the system fast enough for its users. Then stop.

- Measure before you optimize.
- Run independent work at the same time. Set a limit on the parallel calls to each dependency.
- Select the concurrency model that fits the work. The language area tells which model fits which work.
- Reuse connections with a pool.
- Group many small operations into a batch when the dependency supports it.
- Add a cache only when you know how to invalidate it.
- Keep processes stateless, so that you can run more copies of them.

Ask: "Which measurement shows that this is too slow? Which steps do not depend on each other?"

## Checks

- The design answers the question of each principle that applies to it.
- Each new cache, queue, circuit breaker, worker pool, or service has a measured need or a written reason.
- When two principles conflict, the design follows the priority list, or the pull request gives the reason.
