# Loop: try until good enough

Use it when a check can say what is still wrong. Always bound the rounds.

```python
verdict = {
    "type": "object",
    "properties": {"good": {"type": "boolean"}, "problem": {"type": "string"}},
    "required": ["good", "problem"],
}
goal = args["goal"]
problem = ""
for _ in range(3):
    draft = task(f"{goal}\nFix this problem of the last try: {problem}").result()
    review = ask(f"Goal: {goal}\nIs this answer good enough?\n{draft}", verdict)
    if review["good"]:
        break
    problem = review["problem"]
result = draft
```
