# Workflow: plan, do, check

Use it for one piece of work with steps that depend on each other.

```python
goal = args["goal"]
plan = task(f"List the facts needed for this goal, and where to read each: {goal}")
work = task(f"Do the goal: {goal}. Follow the plan.", after=[plan])
check = task("Check each claim of the work. Name what is wrong or has no source.", after=[work])
result = f"{work.result()}\n\nCheck:\n{check.result()}"
```
