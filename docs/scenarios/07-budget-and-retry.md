[← Scenarios](./README.md)

# Scenario 7: token budget

Goal: see the tokens of a deck, reach the budget, and raise it.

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

## Check

- The budget of one deck does not change another deck.
- A writer that finds no tokens left stops, and its slide keeps the old version.

## If it fails

- The budget does not save because the assistant works: wait, then save again.
- To change the default budget of new decks, set `DECKS_TOKEN_BUDGET` in `.env` and restart the API.
