[← Scenarios](./README.md)

# Scenario 4: add requests while the slides are written

Goal: tell a writer something new while it works, and answer a question.

You need a build or a rewrite in progress. See [scenario 3](./03-build.md).

## Steps

1. While the slides are written, type a request that names one slide, for example:

   ```text
   Slide 2: thêm một câu ngắn giải thích virtual node.
   ```

   ![A request typed during a build](./images/04-request-typed.png)

   The request in the pictures also uses a picture. See [scenario 8](./08-pictures.md).

2. Press **Enter**. The assistant passes your words to the writer of that slide. Its answer says which slide gets them.

   ![The assistant passed the request to slide 2](./images/04-request-passed.png)

3. Wait. The writer of the slide writes it once more with your words.

4. A question can show above the slides. It comes from the assistant or from a writer. Select a choice or type your answer. Then select **Gửi câu trả lời**. During a first build or a rebuild of the whole deck, a question shows only after the build ends. The picture shows a question about the token budget, from [scenario 7](./07-budget-and-retry.md).

   ![A question above the editor](./images/07-held.png)

## Check

- The message field takes messages while the slides are written.
- Only the slide that you name is written again.
- If you name a slide that you edited by hand, the writer changes your version.
- A request that names no slide does not change a slide that you edited by hand.
- A question stays until you answer it, a new write of its slide starts, or you select **Dừng tạo**.

## If it fails

- **Trợ lý đang làm việc. Bạn trả lời được khi nó xong.** shows: wait, then answer.
- The slide does not show your words: ask again when the state is **Sẵn sàng**.
