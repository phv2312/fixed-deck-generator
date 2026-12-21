# Scenario 8: publish a deck

Goal: publish one revision of a deck.

You need a deck with the state **Sẵn sàng**. Use the deck of [scenario 2](./02-chat-to-deck.md). The check of the slides needs Chrome or Chromium.

## Steps

1. Select **Phát hành**. The window lists what stops the publish. A deck with no open item shows that nothing blocks it.
2. Select **Đóng**. Change the title of one slide. Select **Phát hành** again. That slide is **Chưa được kiểm tra**.
3. Select **Kiểm tra lại**. The reviewer judges the changed slide. This step uses the model.
4. For each item that stays, fix the slide, or select **Cho qua**.
5. Select **Phát hành bản này**.
6. Select **Mở bản phát hành**. Then select **Tải về**.
7. Change a slide again. Select **Phát hành**.

## Check

- **Phát hành bản này** is not available while an item is open.
- The published page has every slide. The download is one HTML file that opens without the server.
- After step 7, the window shows that the deck changed after the publication. The published page is the old one.

## If it fails

- The window shows **Bộ slide đã đổi**: close the window, open it, and publish again.
- Each slide shows **Chưa kiểm tra được bằng trình duyệt**: install Chrome, or set `CHROME_PATH`.
