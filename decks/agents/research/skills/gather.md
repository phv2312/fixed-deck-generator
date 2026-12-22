# Gather: the same question to many places

Use it to collect the same data from several sources or slides into one table.

```python
row = {
    "type": "object",
    "properties": {"fact": {"type": "string"}, "source": {"type": "string"}},
    "required": ["fact", "source"],
}
jobs = [
    task(f"{args['goal']}\nOne fact with its source URL for: {s['title']}", row)
    for s in args["slides"][:10]
]
result = [job.result() for job in jobs]
```
