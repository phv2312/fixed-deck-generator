# Scenario 1: create a project

Goal: make an empty deck and see that the app opens it.

## Steps

1. Open `http://localhost:5173`. The page shows **Bộ slide của bạn**.
![The start page with the list of decks](./images/01-start-page.png)

2. Select **Bộ slide mới**. You do not type a name.
3. Wait for the project page. The address changes to `/projects/<id>`.

![The new project: an empty chat and the state Draft](./images/01-new-project.png)

## Check

- The project page opens at once. No dialog asks for a name.
- The chat column shows **Tất cả bộ slide** as an arrow, the name **Bộ slide chưa đặt tên**, and the state **Bản nháp**.
- The chat shows **Bộ slide này dùng để làm gì?**.
- The right side shows **Kể cho trợ lý nghe về bộ slide của bạn**.
- Select the arrow in the chat column. The start page shows the new deck in the list. It has no slides yet.

## If it fails

- The button stays on **Đang tạo bộ slide**: the API is not running. Do the quick check in the [README](./README.md).
- A red message shows under the title: read it. It comes from the API.

## Notes

The deck keeps the name **Bộ slide chưa đặt tên** until its plan has a first slide. Then the deck takes the title of that slide. See scenario 2.
