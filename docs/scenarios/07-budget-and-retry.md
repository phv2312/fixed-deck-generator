[← Scenarios](./README.md)

# Scenario 7: token budget and retry

Goal: see the tokens of a deck, reach the budget, raise it, and write a held slide again.

You need a deck with the state **Sẵn sàng**.

## Read the usage

1. Look at the message field. It shows **còn …**, the tokens that are left.

2. Select that text. A panel shows the tokens that are left, the share that is used, a label, the input, the output and the cached tokens.

   ![The usage panel](./images/07-usage.png)

| Label | Share of the budget that is used |
|---|---|
| **Tiết kiệm** | Below 50% |
| **Vừa phải** | 50% to 80% |
| **Gần hết** | 80% to 100% |
| **Hết ngân sách** | 100% |

Cached tokens are a part of the input. The total does not count them.

## Reach the budget

This part does not use the model.

1. In **Ngân sách token**, enter `1000`. Select **Lưu ngân sách**.

2. Close the panel. A notice says that the deck used its budget. The field shows **Đã hết ngân sách**. You cannot send a message.

   ![The budget is used up](./images/07-used-up.png)

3. Set the old budget again. The notice goes away.

## Make a held slide, then retry

This part uses the model.

1. Open the panel. Calculate the used tokens: the budget minus the tokens that are left.

2. Set the budget to the used tokens plus about 10,000.

3. Send `Viết lại slide 3 cho ngắn gọn hơn.`

4. Wait. The assistant starts the writer, but the writer has not enough tokens. A yellow notice says that 1 slide was not written, with **Thử lại**. A question asks **Slide p3 đã hết ngân sách token. Bạn muốn làm gì?**.

   ![A held slide and its question](./images/07-held.png)

5. Set the budget to `512000`.

6. Select **Thử lại**. The notice shows **Đang viết 1 slide**. Wait until it ends.

## Check

- The budget of one deck does not change another deck.
- In a rewrite of named slides, a held slide keeps its old version.
- In a rebuild of the whole deck, a held slide becomes a plain slide, unless you edited it.
- A new slide that is held shows as a plain slide with the texts of the plan.
- **Thử lại** writes only the held slides.

## If it fails

- The slide is written in step 4: set a smaller budget in step 2.
- The chat takes no message in step 3: set a larger budget in step 2.
- The budget does not save because the assistant works: wait, then save again.
- To change the default budget of new decks, set `DECKS_TOKEN_BUDGET` in `.env` and restart the API.

## Known limits

The budget question can stay on the screen while **Thử lại** writes the slide. You do not have to answer it.
