# Scenario 2: make a deck in the chat

Goal: go from an idea to a built deck. The topic in this scenario is consistent hashing.

This scenario needs the Azure OpenAI values in `.env`. It takes a few minutes. Most of the time goes to the assistant.

## Steps

1. Do [scenario 1](./01-create-project.md). Stay on the project page.
2. In the chat, send this message:

   ```text
   I want a short deck about consistent hashing. The audience is software engineers who know basic distributed systems.
   ```

3. The assistant asks questions. Each question shows on the right with choices. Select a choice, or select **Khác** and type your answer. Then select **Gửi câu trả lời**. Answer every question. Short answers are fine. For the theme, pick any one.
4. Wait while the right side shows **Trợ lý đang làm việc**. The state shows **Kế hoạch cần xem** when the plan is ready.
5. Read the plan under **Xem lại kế hoạch**. Check the slide titles. To change something, select **Yêu cầu chỉnh sửa**, write what should change, and select **Gửi chỉnh sửa**. Then read the plan again.
![The plan to review: facts, then the list of slides](./images/02-plan-review.png)

6. Select **Duyệt kế hoạch**. The state changes to **Đã duyệt kế hoạch**, then **Đang tạo**. The right side shows the slide count.
7. Wait until the state shows **Sẵn sàng**. The slide editor opens. You can reload the page or restart the API while the slides are written: the build goes on. **Dừng tạo** stops it.
8. In the chat, ask for a change of one slide, for example "Make slide 2 shorter". The editor stays open while the slide is written. A blue notice shows the count of slides in work. When the assistant has a question, a box above the editor shows it. Answer it there.

![The built deck in the editor](./images/02-deck-ready.png)

The pictures show a finished deck about consistent hashing. Your plan and slides are different, because the assistant writes them again each time.

## Check

- Each answer you send shows in the chat, and the assistant continues.
- The plan lists the slides. The summary says how many slides are planned.
- The deck name in the chat column is now the title of the first slide of the plan. It is no longer **Bộ slide chưa đặt tên**.
- When the build ends, the editor shows a list of slides on the left and the first slide in large size.
- The thumbnails and the large slide show the same slide. Their top edges are on the same line.
- Select **Tất cả bộ slide**. The deck is on the start page with its first slide as a picture and the state **Sẵn sàng**.

## If it fails

- The chat shows **Tin nhắn vừa rồi gửi không được**: send the message again.
- Nothing happens for more than a few minutes: check the terminal of the API for an error. Check the Azure values in `.env`.
- The state stays on **Đang tạo**: reload the page. The state and the chat come from the server.
