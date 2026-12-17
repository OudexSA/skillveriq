---
name: tinydb-json-database
description: "Stores, queries and updates JSON documents in Python with TinyDB 4. Use when code imports tinydb, when a small script, bot or prototype needs a file-based document store without a server, or when TinyDB raises an error, loses writes or returns changed data. Covers queries, document IDs, upserts, tables, caching and the move from TinyDB 3. Not for several processes writing at once, large data, or SQL."
license: MIT
metadata:
  source: "https://github.com/msiemens/tinydb"
  ref: "v4.9.0"
  commit: "1e39ad3a2d9eca57efd9019fd089b5a04676da95"
  version: "4.9.0"
  generator: "skillveriq"
---

# TinyDB 4

A document store in one JSON file, with no server. Written for 4.9.0 (Python 3.10+).

**Decide first:** each write serializes and rewrites the whole file, and nothing protects against two writers. It suits one process and small data. Otherwise use SQLite.

## Set up

```bash
pip install tinydb
```

```python
from tinydb import TinyDB, Query

with TinyDB("db.json", create_dirs=True, indent=2, ensure_ascii=False, encoding="utf-8") as db:
    User = Query()
    db.insert({"name": "Ana", "age": 31, "tags": ["admin"]})
    print(db.search(User.age >= 18))
```

- `create_dirs=True` creates missing parent folders. Without it, a missing folder raises `FileNotFoundError`.
- `indent`, `sort_keys` and `ensure_ascii` go to `json.dumps`. Set `encoding="utf-8"` together with `ensure_ascii=False`, because the default encoding depends on the platform.
- Use `with` or `close()`, so that the file is released and buffered writes are saved.

## Query

| Need | Code |
| --- | --- |
| Two conditions | `(User.age > 18) & (User.name == "Ana")` |
| Not | `~(User.name == "Ana")` |
| Field exists | `User.age.exists()` |
| Nested, or not a valid name | `User.address.city == "Rome"`, `User["postal-code"] == "1000"` |
| Regex anywhere / whole value (case-sensitive) | `User.name.search("na")` / `User.name.matches("A.*")` |
| Value in a list | `User.name.one_of(["Ana", "Bo"])` |
| List field shares any / has all | `User.tags.any(["admin"])` / `User.tags.all(["admin", "ops"])` |
| List of objects | `Group.members.any(User.age > 60)` |
| Compare two fields | `db.search(lambda d: d.get("a") == d.get("b"))` |

`search()` returns a list. `get(cond)` returns the first match or `None`. `count(cond)` and `contains(cond)` do what they say.

## Write

```python
from tinydb import TinyDB, Query
from tinydb.operations import delete, increment

db = TinyDB("write-example.json")
User = Query()

db.insert_multiple([{"name": "Bo", "age": 20}, {"name": "Cy", "age": 40}])
db.update({"active": True}, User.age >= 18)
db.update(increment("age"), User.name == "Bo")
db.update(delete("active"), User.name == "Cy")
db.upsert({"name": "Di", "age": 5}, User.name == "Di")
db.remove(User.name == "Cy")
assert db.get(User.name == "Bo")["age"] == 21
db.close()
```

Each returns the affected document IDs. Read an ID from `doc.doc_id`, and use it as `db.get(doc_id=1)`, `db.update({...}, doc_ids=[1])` or `db.remove(doc_ids=[1])`.

Separate collections: `db.table("orders")` has the same methods.

## Pitfalls

- **`update(fields)` without a condition changes every document.** `remove()` without one raises `RuntimeError`; use `truncate()` to empty a table.
- **Parentheses around each comparison are required.** `User.a == 1 & User.b == 2` raises `TypeError`.
- **Treat results of `search()` as read-only.** They are the cached objects, so changing one corrupts the next identical search. Copy with `dict(doc)`, or `copy.deepcopy(doc)` for nested data.
- **Another process changed the file?** A repeated search may return old results. Call `db.clear_cache()`.
- **`CachingMiddleware` holds up to 1000 writes in memory.** The file stays empty until `close()` or `db.storage.flush()`, so a crash loses them.
- **Only JSON types.** A `datetime` raises `TypeError: Object of type datetime is not JSON serializable`; store `value.isoformat()`. Integer keys come back as strings.
- **Ordering against a different type raises `TypeError`.** `User.name < 3` fails if a name is text. A missing field just does not match.
- **`any` and `all` on a string field compare characters.** Use `search` for text.
- **An empty list matches `all(condition)`** but not `all(["x"])`.
- **Updates are not transactions.** If an operation such as `increment("x")` hits a document without `x`, it raises `KeyError`. With in-memory or cached storage, earlier documents stay changed.
- **Moving documents between tables keeps their ID**, so it can raise `ValueError: Document with ID 1 already exists`. Insert `dict(doc)` to get a new one.
- **A field named like a query method** (`search`, `map`, `any`, `test`) must be written `User["map"]`.
- **Never build queries, `map` or `test` functions, or storage options from user input.** They run as code in your process.

## Old names that no longer exist

Read [references/migration.md](references/migration.md) when code uses `purge`, `default_table=`, `.has(` or `query in db`, or when it was written for TinyDB 1 to 3.
