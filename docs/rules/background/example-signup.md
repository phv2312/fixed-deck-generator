# Example: Send a Welcome Email After a Signup

This example adds one problem to [example.md](./example.md): the request also writes a row. A signup creates the user and returns it, then sends a welcome email.

The endpoint starts the workflow after the commit. A crash between the commit and the start leaves a user with no email. Thus a reconcile workflow on a schedule finds these users and starts the job. The rules are in [starting.md](./starting.md#after-a-database-write) and [patterns.md](./patterns.md#reconcile).

The `SendWelcome` workflow and its activity are as in sections 3 and 4 of example.md. Its activity writes the record `welcome-{user_id}` to `sent_emails`.

The examples omit imports.

## 1. One start function

```python
# app/users/starts.py
async def start_welcome(client: Client, user_id: UUID) -> None:
    """Start the welcome email of one user. A repeated start is a success."""
    try:
        await client.start_workflow(
            "SendWelcome",  # the type name, so that starts.py does not import workflows.py
            WelcomeInput(user_id=user_id),
            id=f"welcome-{user_id}",
            task_queue=USERS_QUEUE,
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    except WorkflowAlreadyStartedError:
        return
```

The endpoint and the reconcile both call it. `"SendWelcome"` is the name of the workflow class.

## 2. The endpoint

```python
# app/users/router.py
@router.post("/users", status_code=status.HTTP_201_CREATED)
async def sign_up(body: SignUp, users: UserServiceDep, temporal: TemporalDep) -> UserResponse:
    """Create the user, then start the welcome email."""
    user = await users.create(body)  # The UnitOfWork of the service commits.
    try:
        await start_welcome(temporal, user.id)
    except Exception:
        logger.exception("welcome_start_failed", user_id=str(user.id))  # The reconcile starts it.
    return UserResponse.model_validate(user, from_attributes=True)
```

The user exists after the commit. Thus a start error does not fail the request.

## 3. The reconcile

```python
# app/users/workflows.py
@workflow.defn
class ReconcileWelcome:
    """Start the welcome email of each recent user that has none."""

    @workflow.run
    async def run(self) -> None:
        after_id: UUID | None = None
        failures = 0
        while True:
            page = await workflow.execute_activity_method(
                UserActivities.users_without_welcome,
                PageInput(after_id=after_id),
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=RetryPolicy(maximum_attempts=3),
            )
            for user_id in page.user_ids:
                try:
                    await workflow.execute_activity_method(
                        UserActivities.start_welcome_if_absent,
                        WelcomeInput(user_id=user_id),
                        start_to_close_timeout=timedelta(seconds=10),
                        retry_policy=RetryPolicy(maximum_attempts=3),
                    )
                except ActivityError:
                    workflow.logger.exception("The start of one welcome email failed.")
                    failures += 1
            if page.last_id is None:
                break
            after_id = page.last_id
        if failures:
            raise ApplicationError(f"{failures} starts failed.", non_retryable=True)


# app/users/activities.py, in UserActivities
@activity.defn
async def users_without_welcome(self, params: PageInput) -> Page:
    """Return the next 500 users, 5 minutes to 3 days old, with no welcome email record."""
    async with self._database.session() as session:
        service = UserService(UserRepository(session), UnitOfWork(session))
        user_ids = await service.without_welcome(
            newest=timedelta(minutes=5),
            oldest=timedelta(days=3),
            after_id=params.after_id,
            limit=500,
        )
    return Page(user_ids=user_ids, last_id=user_ids[-1] if len(user_ids) == 500 else None)


@activity.defn
async def start_welcome_if_absent(self, params: WelcomeInput) -> None:
    """Start the welcome email when Temporal has no run of it."""
    try:
        await self._temporal.get_workflow_handle(f"welcome-{params.user_id}").describe()
    except RPCError as error:
        if error.status != RPCStatusCode.NOT_FOUND:
            raise
        await start_welcome(self._temporal, params.user_id)


# app/users/repositories.py, in UserRepository
async def without_welcome(
    self, newest: timedelta, oldest: timedelta, after_id: UUID | None, limit: int
) -> list[UUID]:
    """Return the ids of users in the age window with no welcome email record, by id."""
    now = func.now()
    sent = exists().where(SentEmail.key == literal("welcome-") + cast(User.id, String))
    query = (
        select(User.id)
        .where(User.created_at.between(now - oldest, now - newest), ~sent)
        .order_by(User.id)
        .limit(limit)
    )
    if after_id is not None:
        query = query.where(User.id > after_id)
    return list(await self._session.scalars(self.restrain(query)))
```

- The window ends at 3 days. Keep it shorter than the retention period of the namespace.
- At the first deploy, insert a welcome email record for each existing user.

## 4. Worker and schedule

- Register `SendWelcome`, `ReconcileWelcome`, and their activities on the worker of `USERS_QUEUE`. Without them, the scheduled reconcile waits, and `SKIP` blocks each later run.
- The `SCHEDULES` of [setup-code.md](./setup-code.md#schedules) already show this reconcile: every 5 minutes, with `ScheduleOverlapPolicy.SKIP`.

## 5. Tests

- A repeated `start_welcome` gives one run.
- The reconcile starts a job for a user in the window with no record and no run.
- The reconcile does not start a job for a user with a failed run, a running run, or a record.
- The reconcile reads a second page.
