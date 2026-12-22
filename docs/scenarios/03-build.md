[← Scenarios](./README.md)

# Scenario 3: build the deck in the background

Goal: see that the server writes the slides, also when you do not look.

Do this directly after [scenario 2](./02-idea-to-plan.md).

## Steps

1. Look at the right side. It shows one place for each slide, the count **Đã tạo x/y slide**, and **Dừng tạo**. A slide shows as soon as it is written.

   ![The build view with one slide written](./images/03-building.png)

   This picture comes from the rebuild of [scenario 6](./06-rebuild.md), which writes two slides. Thus the count is 1/2.

2. Reload the page. The progress is still there.

3. Stop the API with **Ctrl+C**, then start it again. Reload the page. The build continues, and the written slides stay.

4. Wait until the state is **Sẵn sàng**. The slide editor opens.

   ![The finished deck in the editor](./images/03-deck-ready.png)

5. To stop a write, select **Dừng tạo**. You can try it later: do scenario 5, then ask the chat to write one slide again, and select **Dừng tạo** while it is in work.

   ![The notice after a stop](./images/03-stopped.png)

## Check

- The state is **Đang tạo** during the first build.
- A reload and a restart do not start the deck from zero.
- After **Dừng tạo** of one slide, the deck keeps the slides that it had. The notice says **Đã dừng tạo bộ slide**.
- After a stop, only a message from you starts the writers again.

## If it fails

- The state stays on **Đang tạo**: read the terminal of the API. A silent writer is stopped after 2 minutes and starts again.
- A yellow notice says that a slide was not written: see [scenario 7](./07-budget-and-retry.md).
