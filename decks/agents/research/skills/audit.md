# Audit: finders, then verifiers

Use it to find problems. One agent finds them, another one tries to disprove each.

```python
found = {
    "type": "object",
    "properties": {"problems": {"type": "array", "items": {"type": "string"}}},
    "required": ["problems"],
}
real = {"type": "object", "properties": {"real": {"type": "boolean"}}, "required": ["real"]}
deck = "\n".join(f"{s['title']}: {s['summary']}" for s in args["slides"])
angles = ["wrong or stale figures", "claims without a source"]
finders = [task(f"{args['goal']}\nFind {a} in:\n{deck}", found) for a in angles]
problems = [p for finder in finders for p in finder.result()["problems"]][:8]
checks = [(p, task(f"Try to disprove this problem: {p}\nDeck:\n{deck}", real)) for p in problems]
result = "\n".join(p for p, check in checks if check.result()["real"]) or "No problem found."
```
