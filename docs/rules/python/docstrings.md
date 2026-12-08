# Docstrings and comments

Write code that explains itself with names and types. Do not add a docstring or a comment by default.

## When to add one

Add a docstring or a comment only for a fact that the reader cannot get from the code. Examples:

- A precondition that the caller must obey.
- The reason for an unusual line.

Keep it short. Do not repeat the signature or the body.

## Docstrings that change behavior

Some docstrings are data at runtime. Do not remove one before you check its readers.

- A tool of an agent must have a docstring. The model reads it.
- The docstring of a Pydantic model goes into its JSON schema. OpenAPI and structured output use that schema.
