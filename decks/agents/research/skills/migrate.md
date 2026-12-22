# Migrate: the same change to each slide

Use it to plan one change of style or wording for every slide. The script cannot change the deck: it returns one instruction per slide, which the user gives to the deck assistant.

```python
lines = []
jobs = [
    (
        s,
        task(
            f"{args['goal']}\nWrite one instruction to restyle this slide: {s['title']}: {s['summary']}"
        ),
    )
    for s in args["slides"]
]
for slide, job in jobs:
    try:
        lines.append(f"{slide['id']} ({slide['title']}): {job.result()}")
    except CallFailed as error:
        lines.append(f"{slide['id']} ({slide['title']}): no instruction, {error}")
result = "\n".join(lines)
```
