# Document modeling

This file covers the shape of the documents, the indexes, and the changes of stored data. The repository code is in [base-repository.md](./base-repository.md).

## Data model

Design the documents from the queries, not from the entities. List the reads and the writes first.

- One aggregate is one document. Put data in the same document when code reads it and changes it together, and its size has a limit.
- Use a reference (the id of another document) when the child data has no limit, has its own life cycle, or is read alone.
- **Never use an unbounded array.** A document has a limit of 16 MB. A large array also makes the index and the update slow.
- `Field(max_length=...)` checks the size only when the model is read. Limit the array when you write. Use `$push` with `$each` and `$slice`. Or add `{"items.N": {"$exists": False}}` to the filter of the update.
- For data that grows, use a child collection. When only the newest items matter, keep a small embedded subset.
- Do not keep the same data in two places, unless you accept that a copy can be old. Write the owner of each copy in a comment.
- BSON stores a `datetime` with millisecond precision.
- Store money as an integer of the smallest unit, or as `Decimal128`. Pydantic does not convert a `Decimal` for you, so convert it in the model. Never use `float`.

## Indexes

- Each query has an index. A test checks it with `explain()`: the winning plan has no `COLLSCAN` stage.
- Declare the indexes of a repository in `INDEXES`. Create each index with `named_index`. See [README.md](./README.md#shared-code-in-appdb). A check in [operations.md](./operations.md#checks) finds a direct `IndexModel` call.
- The migration command calls `create_indexes` for each repository. Never create indexes when the application starts in production. A new index on a large collection uses much memory and I/O.
- Order the fields of a compound index: equality fields, then sort fields, then range fields.
- Put the scope field (for example `tenant_id`) first in each index, also in a unique index. Otherwise two tenants cannot use the same value.
- With soft delete, give a unique index a `partialFilterExpression` that matches only live documents. Otherwise a deleted document blocks a new one with the same value. The queries must contain the same condition. Then they can use the index.

## Schema changes

MongoDB does not enforce a schema. The pydantic model is the schema, and a document of an old shape can stay in the collection for a long time.

- Add a field as optional with a default. Then old documents stay valid.
- To change a shape, use expand and contract: (1) read both shapes and write the new one, (2) copy the old documents with a backfill migration, (3) remove the code for the old shape.
- Convert an old shape in a `model_validator(mode="before")`. Use `schema_version` to decide. The next write saves the new shape.
- Keep a test with stored documents of each old `schema_version`.
- A migration is a numbered script in `<app>/db/migrations/`. It is idempotent and works in batches.
- A `migrations` collection records each applied script. The migration command runs the scripts and creates the collections and the indexes. It runs before the new code is deployed.
