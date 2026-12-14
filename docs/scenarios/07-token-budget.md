# Scenario 7: watch the token budget

Goal: see how many tokens a deck used, change its budget, and see the chat stop when the budget is used up. Use the deck of [scenario 2](./02-chat-to-deck.md).

## Steps

1. Open the deck. Next to the message field is a ring with a percentage. It shows the share of the token budget that is used.
2. Send a message in the chat. When the answer ends, the percentage grows.
3. Select the ring. A panel opens. It shows the percentage, a label (**Tiết kiệm**, **Vừa phải**, **Gần hết** or **Hết ngân sách**), the tokens used and left, the input, the output, and the cached tokens.
4. In **Ngân sách token**, enter `1000` and select **Lưu ngân sách**. The panel shows that the budget is used up.
5. Look at the chat. A notice says that the deck used its budget, and the message field does not take a message.
6. Enter `512000` and select **Lưu ngân sách**. The notice goes away and you can send a message again.

## Check

- The percentage grows after each answer of the assistant, also after the build of the deck.
- The label follows the share: **Tiết kiệm** below 50%, **Vừa phải** to 80%, **Gần hết** to 100%, then **Hết ngân sách**.
- Cached tokens are a part of the input. They do not add to the total.
- A deck at its budget cannot send a message. A new budget removes the block at once.
- The budget of one deck does not change another deck.

## If it fails

- The ring is missing: the usage did not load. Reload the page.
- The budget does not save and the panel says the assistant is working: wait for the turn to end, then save again.
- To change the default budget of new decks, set `DECKS_TOKEN_BUDGET` in `.env` and restart the API.
