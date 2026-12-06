# Example: Send a Receipt Email

This example is the most common background job: one step that must not be lost. Copy it, and change the names. Each part links to the rule that explains it.

The job: after an order is paid, send its receipt email. A failed email API or a worker crash does not lose the email. A repeated request does not send it again. A rare crash can send it a second time.

The examples omit imports. The setup that each repo does one time, for example the Temporal client and the interceptor, is in [setup.md](./setup.md).

## 1. The input and the task queue

```python
# app/orders/flows.py
ORDERS_QUEUE = "orders"


class ReceiptInput(BaseModel):
    order_id: UUID
```

The input is one pydantic model with ids only. See [workflows.md](./workflows.md#input-and-output).

## 2. Start the workflow

```python
# app/orders/router.py
@router.post("/orders/{order_id}/receipt", status_code=status.HTTP_202_ACCEPTED)
async def request_receipt(order_id: UUID, temporal: TemporalDep) -> None:
    """Send the receipt email of the order in the background."""
    try:
        await temporal.start_workflow(
            SendReceipt.run,
            ReceiptInput(order_id=order_id),
            id=f"receipt-{order_id}",
            task_queue=ORDERS_QUEUE,
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    except WorkflowAlreadyStartedError:
        return  # The receipt is already sent.
```

- The endpoint returns `202` and no status. The caller does not wait for the email.
- The id and the two policies make a repeated request safe. See [starting.md](./starting.md#ids-and-policies).
- When the same request also writes a row, see [example-signup.md](./example-signup.md).

## 3. The workflow

```python
# app/orders/workflows.py
with workflow.unsafe.imports_passed_through():
    from app.orders.activities import OrderActivities
    from app.orders.flows import ReceiptInput


@workflow.defn
class SendReceipt:
    """Send the receipt email of one order."""

    @workflow.run
    async def run(self, params: ReceiptInput) -> None:
        await workflow.execute_activity_method(
            OrderActivities.send_receipt,
            params,
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=RetryPolicy(maximum_attempts=10),
        )
```

See [activities.md](./activities.md#errors-and-retries) for the timeout and the retry limit, and [workflows.md](./workflows.md#failures) for the last failed attempt.

## 4. The activity and the service

```python
# app/orders/activities.py
class OrderActivities:
    """The activities of the order feature."""

    def __init__(self, database: Database, mailer: Mailer) -> None:
        self._database = database
        self._mailer = mailer

    @activity.defn
    async def send_receipt(self, params: ReceiptInput) -> None:
        """Send the receipt email of one order."""
        async with self._database.session() as session:
            service = ReceiptService(
                OrderRepository(session),
                SentEmailRepository(session),
                self._mailer,
                UnitOfWork(session),
            )
            await service.send(params.order_id)


# app/orders/services.py
class ReceiptService:
    async def send(self, order_id: UUID) -> None:
        """Send the receipt email of the order at most a few times."""
        async with self._uow:  # Insert, send, commit: one transaction, in this order.
            if not await self._sent_emails.add(f"receipt-{order_id}"):
                return  # An earlier attempt sent it.
            order = await self._orders.get(order_id)
            await self._mailer.send(order.email, ReceiptEmail(order))


# app/db/sent_emails.py, shared by each feature that sends email
class SentEmail(Base):
    """The record of one sent email. The key is its operation key."""

    __tablename__ = "sent_emails"
    key: Mapped[str] = mapped_column(primary_key=True)


class SentEmailRepository:
    async def add(self, key: str) -> bool:
        """Insert the record of one email. Return False when the record exists."""
        result = await self._session.execute(
            insert(SentEmail).values(key=key).on_conflict_do_nothing().returning(SentEmail.key)
        )
        return result.scalar_one_or_none() is not None
```

- Temporal can run an activity more than one time. The record with the operation key `receipt-{order_id}` stops a second send. See [activities.md](./activities.md#an-effect-without-an-idempotency-key).
- Add a migration for the `sent_emails` table. See [../backend/sql.md](../backend/sql.md#migrations).
- The `Mailer` has a client timeout of 10 s. A timeout or a `5xx` response raises `MailerUnavailableError`, with `RETRYABLE = True`.

## 5. Register the worker

```python
# app/temporal_main.py, in the list of workers
Worker(
    container.temporal,
    task_queue=ORDERS_QUEUE,
    workflows=[SendReceipt],
    activities=[container.order_activities.send_receipt],
    interceptors=[AppErrorInterceptor()],
)
```

See [setup.md](./setup.md#worker-process).

## 6. Tests

```python
# tests/orders/test_workflows.py
HISTORIES = Path(__file__).parent / "histories"


async def test_two_starts_send_one_email(database: Database) -> None:
    mailer = FakeMailer()
    activities = OrderActivities(database, mailer)
    async with (
        await WorkflowEnvironment.start_time_skipping(
            data_converter=pydantic_data_converter
        ) as env,
        Worker(
            env.client,
            task_queue=ORDERS_QUEUE,
            workflows=[SendReceipt],
            activities=[activities.send_receipt],
            interceptors=[AppErrorInterceptor()],
        ),
    ):
        order_id = uuid4()
        await request_receipt(order_id, env.client)
        await request_receipt(order_id, env.client)
        handle = env.client.get_workflow_handle(f"receipt-{order_id}")
        await handle.result()
        path = HISTORIES / "send_receipt-v1.json"  # Increase the version with each change.
        if os.environ.get("SAVE_HISTORIES") and not path.exists():  # Then commit the file.
            HISTORIES.mkdir(exist_ok=True)
            path.write_text((await handle.fetch_history()).to_json())
    assert len(mailer.sent) == 1


def test_histories_exist() -> None:
    assert sorted(HISTORIES.glob("*.json")), "Run the tests once with SAVE_HISTORIES=1."


@pytest.mark.parametrize("path", sorted(HISTORIES.glob("*.json")), ids=lambda path: path.stem)
async def test_replay(path: Path) -> None:
    """Replay each saved history with the current code."""
    replayer = Replayer(workflows=[SendReceipt], data_converter=pydantic_data_converter)
    await replayer.replay_workflow(WorkflowHistory.from_json(path.stem, path.read_text()))
```

Also write the activity tests of [activities.md](./activities.md#tests). When the workflow changes, see [workflows.md](./workflows.md#change-a-workflow).

For a bigger job, see the reading paths in [README.md](./README.md#reading-paths).
