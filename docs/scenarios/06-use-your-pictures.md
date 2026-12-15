# Scenario 6: use your pictures

Goal: upload a picture, mention it in the chat, and see it on a slide.

You need a deck. A new deck works for steps 1 to 4. Step 5 needs a deck with the state **Sẵn sàng**.

## Steps

1. Open a deck. Select the paperclip next to the message field, or drop a picture file on the field.
2. Wait. A thumbnail with `@u1` shows above the field, and `@u1` is in your message.
3. Type `@`. A list of your pictures opens. Use the arrow keys and **Enter** to choose one.
4. Ask for a deck that uses the picture, for example `Make a 3 slide deck and use @u1 on one slide`.
5. In a ready deck, ask `Rewrite the title slide and use @u1`.

## Check

- Your message shows the thumbnail next to `@u1`.
- The slide that you named shows the picture.
- After step 5, the other slides do not change.
- If you mention a picture that does not exist, the assistant asks which picture you mean.
- A file that is not a PNG, JPEG, or WebP picture shows an error.

## If it fails

- The upload fails: check the size. The limit is 10 MB.
- The slide does not show the picture: ask again, and name the slide and `@u1`.

## Known limits

- You cannot delete a picture. Delete the deck to remove it.
- The assistant draws only the pictures that you uploaded. It does not make new pictures.
