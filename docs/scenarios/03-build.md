[← Scenarios](./README.md)

# Scenario 3: build the deck in the background

Goal: see that the server writes the slides, also when you do not look.

Do this directly after [scenario 2](./02-idea-to-plan.md).

## Steps

1. Look at the right side. It shows one place for each slide, the count **Đã tạo x/y slide**, and **Dừng tạo**. The chat takes messages during this time. A slide shows as soon as it is written.

   ![The build view with one slide written](./images/03-building.png)

   This picture comes from the rebuild of [scenario 6](./06-rebuild.md), which writes two slides. Thus the count is 1/2.

2. Reload the page. The progress is still there.

3. Wait until the state is **Sẵn sàng**. The slide editor opens.

   ![The finished deck in the editor](./images/03-deck-ready.png)

4. To stop a write, select **Dừng tạo**. You can try it later: do scenario 5, then ask the chat to write one slide again, and select **Dừng tạo** while it is in work.

## Check

- The state is **Đang tạo** during the first build.
- A reload does not start the deck from zero.
- After **Dừng tạo**, the deck keeps the slides that it had.

## If it fails

- The state stays on **Đang tạo**: read the terminal of the API.
- A slide is missing at the end: send a message such as `Viết các slide còn thiếu.`.

## Known limits

A restart of the API stops the writers. The written slides stay. Ask in the chat to write the missing ones.
