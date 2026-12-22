# 10. Research program

Let an agent write a script that divides a goal among researchers. This needs macOS.

1. Open a project. Click **Nghiên cứu** in the header.
2. Write a goal with a public URL, for example `Read https://example.com and say what it is for.` Click **Bắt đầu**.
3. Wait. The dialog shows the state and the number of calls.
4. When the program asks to continue, select **Chạy tiếp** or **Dừng**. Then send the answer.
5. Read the result. To use it in the deck, copy it into the chat.

Checks:

- [ ] The chat and the slides stay usable while the program runs.
- [ ] The deck does not change.
- [ ] **Dừng** stops the program.
- [ ] After a restart of the API, a running program goes on.

If it fails, check that the machine has `/usr/bin/sandbox-exec`. A server that runs inside another sandbox cannot start it.
