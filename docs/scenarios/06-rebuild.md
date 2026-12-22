[← Scenarios](./README.md)

# Scenario 6: rebuild and keep your edits

Goal: build the whole deck again, and see that the app does not write over a slide that you edited by hand.

First do [scenario 5](./05-edit-slides.md) and change some words on slide 1.

## Steps

1. Send this message:

   ```text
   Dựng lại toàn bộ bộ slide theo kế hoạch.
   ```

2. The assistant asks you to confirm, because a rebuild costs tokens. Send `Có`. The words of the question can be different.

   ![The assistant asks you to confirm](./images/06-confirm.png)

3. Read the answer. It names the slide that you edited and says that the slide stays.

4. Wait until the state is **Sẵn sàng**. Open slide 1.

## Edit a slide during a rewrite

1. Ask the chat to write two slides again.

2. While a blue notice says **Đang viết 2 slide. Bạn vẫn sửa được các slide khác.**, change some words on one of those two slides.

3. Wait for the end. Your version of that slide stays. A notice says **Đã giữ 1 slide bạn sửa trong lúc tạo.** A question ends with **Đổi ý?**.

4. If you want the new version, ask in the chat: name the slide and say what to change. An answer to **Đổi ý?** does not write over your slide.

There is no picture of this part.

## Check

- After the rebuild, slide 1 has your words.
- A request that names no slide does not change a slide that you edited by hand.
- A request that names the slide and says what to change does change it. The new version starts from your version.

## Known limits

During a rebuild of the whole deck, the right side shows only the slides that are in work. Your edited slide is not in that list, and the numbers there start at 1 for the first slide in work. It comes back when the build ends. You cannot edit the other slides during that time.

![The build view hides the slide that stays](./images/03-building.png)
