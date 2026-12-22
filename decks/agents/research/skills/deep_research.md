# Deep research: questions, sources, report

Use it for a broad question. Split it, research the parts together, then join them.

```python
questions = ask(
    f"Split into at most 4 questions: {args['goal']}",
    {
        "type": "object",
        "properties": {"questions": {"type": "array", "items": {"type": "string"}}},
        "required": ["questions"],
    },
)["questions"][:4]
parts = [task(f"Answer with the URL of each source: {q}") for q in questions]
report = task(f"Write a short report for: {args['goal']}. Keep the URLs.", after=parts)
result = report.result()
```
