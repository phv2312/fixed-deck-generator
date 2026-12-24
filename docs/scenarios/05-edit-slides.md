[← Scenarios](./README.md)

# Scenario 5: edit slides

Goal: change slides in the editor. Each change shows at once.

You need a deck with the state **Sẵn sàng**.

## Parts of the editor

| Part | Use |
|---|---|
| Slide list, on the left | Open a slide. The menu of a thumbnail adds, moves and deletes slides. |
| Bar above the slide | **Hoàn tác**, **Làm lại**, **Nhân đôi khối**, **Xóa khối**, **Bảng** and **Sửa bằng AI**. |
| Slide, in the middle | Click a text or a table cell to edit it. Click another block to select it. |
| **Đã lưu**, at the top right | The server has your last change. |

## Edit by hand

1. Point at a block of slide 1. An outline shows. Click it.

   ![A selected block](./images/05-select-block.png)

2. Click a text and change the words.

   ![A text in edit mode](./images/05-edit-text.png)

3. Click outside the text. The app saves it and shows **Đã lưu**.

   ![The saved change](./images/05-saved.png)

4. If the slide has a table, click a cell and type. The **Bảng** button adds and removes rows and columns.

5. Select **Hoàn tác**, then **Làm lại**.

## Ask the AI

This part uses the model.

1. Click a block. Select **Sửa bằng AI**.

2. Write the change, for example `Rút thành một câu ngắn hơn.`. Select **Sửa**.

   ![The AI edit dialog](./images/05-ai-edit.png)

3. Wait some seconds. Only that block changes.

   ![The block after the AI edit](./images/05-ai-done.png)

4. To let the AI change the whole slide, click an empty part of the slide to remove the selection. Then select **Sửa bằng AI**.

## Add and move slides

1. Point at a thumbnail. Select its three dots.

   ![The menu of a thumbnail](./images/05-slide-menu.png)

2. Select **Thêm slide phía sau**. Select **Slide trống**, **Nhân đôi slide liền trước** or **Để AI soạn slide**. Select **Thêm**.

   ![The add slide dialog](./images/05-add-slide.png)

3. In the same menu, select **Đưa lên trên**, then **Đưa xuống dưới**.

4. Select **Xóa slide**, and confirm, to remove the new slide.

## Check

- Each change shows on the large slide and on its thumbnail. You do not reload the page.
- A pasted text has no style. Only the words stay.
- Reload the page. Your changes are still there.
- A new slide has the theme of the deck.

## If it fails

- **Bộ slide đã thay đổi ở nơi khác và đã được tải lại**: do the change again.
- **Trợ lý đang làm việc trên bộ slide này**: wait, then do the change again.
- **Chỉnh sửa chưa được lưu và đã được hoàn lại**: the server refused the slide. Try a smaller change.

## Known limits

The editor does not check the layout. A long text can leave its box. Use **Sửa bằng AI** to correct it.
