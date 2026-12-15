# Scenario 3: edit slides

Goal: change a slide with the editor. Each edit must show on the slide at once, without a reload.

You need a deck with the state **Sẵn sàng**. Use the deck of [scenario 2](./02-chat-to-deck.md). Do the edits on a copy if the deck is important.

## Parts of the editor

- **Slide list** on the left. Select a thumbnail to open that slide. The menu of a thumbnail adds, moves, and deletes slides.
- **Slide** in the middle. The slide is a web page in a frame. Select a block to see its outline.
- **Bottom bar.** Buttons to undo, redo, delete a block, copy a block, and **Sửa bằng AI**. **Đã lưu** shows next to them. When you select a table, the bar also has buttons to add and remove rows and columns.

## Steps

1. Open slide 2. Select the title. An outline shows around it.
2. Double-click the title. Change the words. Select outside the text to save.
3. Select a table. Double-click a cell and type in it.
4. With the table selected, select **Thêm hàng**, then **Xóa hàng**, then **Thêm cột**, then **Xóa cột**.
5. Select a block and select **Nhân đôi khối**. Select the copy and select **Xóa khối**.
6. Select **Hoàn tác** until the slide has its first form. Select **Làm lại** once.
7. Select a block and select **Sửa bằng AI**. Type an instruction, for example `Make the text shorter`, and select **Sửa**. Only that block changes.
8. Select no block and select **Sửa bằng AI**. The hint says that the AI can change the whole slide.
9. In the menu of a thumbnail, select **Thêm slide phía sau**. Try **Slide trống**, **Nhân đôi slide liền trước**, and **Để AI soạn slide**.
10. In the same menu, select **Đưa xuống dưới**, then **Đưa lên trên**.

## Check

- Every change in steps 2 to 10 shows on the large slide and on its thumbnail within a second or two. You never reload the page.
- The bottom bar shows **Đã lưu** after each edit.
- A pasted text has no style. Only the words stay.
- Reload the page. Your edits are still there.
- A new slide has a page number and the same theme as the others.

## If it fails

- A change does not show: reload once. If it still does not show, check the terminal of the API.
- The editor shows a message that the deck changed somewhere else: the app reloaded the deck. Do the edit again.
- The editor shows **Trợ lý đang làm việc trên bộ slide này**: wait. The editor is locked while the assistant works.
- **Chỉnh sửa chưa được lưu và đã được hoàn lại**: the server refused the slide, for example because the page has no `<section>`. Try a smaller change.

## Known limits

- The editor does not check the layout. A long text can leave its box. Use **Sửa bằng AI** to fix it.
- A picture in a slide must be one of the pictures that you uploaded to the deck.
