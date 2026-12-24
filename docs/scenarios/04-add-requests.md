[← Scenarios](./README.md)

# Scenario 4: add requests while the slides are written

Goal: tell a writer something new while it works.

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

3. Wait until the slide shows.

## Check

- The message field takes messages while the slides are written.
- The slide follows your words.

## If it fails

- The slide does not show your words: ask again when the state is **Sẵn sàng**.
