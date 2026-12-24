[← Scenarios](./README.md)

# Scenario 10: change the layout and delete a deck

Goal: get more room for the slides, and remove a deck. This scenario does not use the model.

You need a built deck.

## Fold the chat

The fold button shows only when the window is at least 1200 pixels wide.

1. Open the deck. Select the icon at the top left of the slide panel, **Thu gọn khung trò chuyện**.

2. The chat goes away, and the slide gets the room. To open the chat again, select the chat icon at the same place, **Mở khung trò chuyện**.

   ![The chat is folded](./images/10-chat-folded.png)

3. Make the window narrower than 1024 pixels. The chat moves below the slides, and there is no fold button.

   ![A narrow window](./images/10-narrow.png)

## Delete a deck

Use a deck that you do not need.

1. Select the arrow in the header. The start page shows each deck as a card, with its first slide and its state.

   ![The start page with one deck](./images/10-start-with-deck.png)

2. Point at the card. Select the trash icon. A dialog asks **Xóa bộ slide này?**.

   ![The delete dialog](./images/10-delete-dialog.png)

3. Select **Hủy**. The deck stays.

4. Select the trash icon again. Select **Xóa bộ slide**.

5. Open the old address of the deck, `/projects/<id>`.

## Check

- Folding the chat does not lose messages.
- After the delete, the card is gone.
- The old address shows that the deck does not exist, with a way back to **Tất cả bộ slide**.

## Known limits

Do not fold the chat and then make the window between 1024 and 1199 pixels wide. The chat then covers the slides. Make the window wider to correct this.

## If it fails

The dialog says that the assistant still works: wait, then delete again.
