[← Scenarios](./README.md)

# Scenario 8: use your pictures

Goal: upload a picture and put it on a slide.

You need a deck and a PNG, JPEG or WebP picture of 10 MB or less.

## Steps

1. Select the paperclip below the message field. Select your picture. You can also drop the file on the field.

2. Wait. The picture shows above the field with its id, `@u1`. The id is also in the message field.

   ![An uploaded picture](./images/08-uploaded.png)

3. Type `@`. A list of your pictures shows, each with a description that the model made. Select one with the arrow keys and **Enter**.

   ![The list of pictures](./images/08-mention.png)

4. Ask for a slide with the picture. The best time is in the first message, before the plan. For example: `Làm bộ slide 3 trang về consistent hashing và dùng @u1 ở slide 2.`

5. Approve the plan. Read the slide when the build ends.

   ![The picture on slide 2](./images/08-slide.png)

## Check

- Your message shows the small picture next to `@u1`.
- The slide that you named shows the picture.
- In a built deck, the other slides do not change.
- If you name a picture that does not exist, the assistant asks which picture you mean.

## If it fails

- The upload fails: check the type and the size.
- The slide does not show the picture: ask again. Name the slide and `@u1`.

## Known limits

- A picture that you add to a built deck is not reliable. The plan of that slide has no picture, so the writer can leave it out or report that it has none. The assistant can say that the slide is ready before it is. Look at the slide.
- You cannot delete a picture. Delete the deck to remove it.
- The assistant does not make new pictures.
