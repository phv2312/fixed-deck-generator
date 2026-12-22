[← Scenarios](./README.md)

# Scenario 1: create a deck

Goal: make an empty deck and see that the app opens it. This scenario does not use the model.

## Steps

1. Open `http://localhost:5173`. The page shows **Bộ slide của bạn**.

   ![The start page with no deck](./images/01-start-page.png)

2. Select **Bộ slide mới**. You do not type a name.

3. Wait for the project page. The address changes to `/projects/<id>`.

   ![A new deck with an empty chat](./images/01-new-deck.png)

## Check

- The page opens at once. No dialog asks for a name.
- The header shows an arrow, **Bộ slide chưa đặt tên**, the state **Bản nháp** and **Ghi nhớ**.
- The chat shows **Bộ slide này dùng để làm gì?**.
- The right side shows **Slide đầu tiên bắt đầu từ lời kể của bạn**.
- The message field shows the tokens that are left.
- The arrow goes to the start page. The new deck is in the list.

## If it fails

- A red message shows: the API possibly does not run. Do the quick check in the [README](./README.md).
