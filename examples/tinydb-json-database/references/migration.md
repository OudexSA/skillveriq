# From TinyDB 1-3 to 4

| Old | Now |
| --- | --- |
| `db.purge()` | `db.truncate()` |
| `purge_table(name)` | `db.drop_table(name)` |
| `purge_tables()` | `db.drop_tables()` |
| `TinyDB(default_table="x")` | `db.default_table_name = "x"` |
| `TinyDB(table_class=C)` | `TinyDB.table_class = C` |
| `where("f").contains("x")` | `where("f").search("x")` |
| `where("f").has("g")` | `where("f").g` |
| `query in db` | `db.contains(query)` |
| `where("f")` alone, as an existence test | `where("f").exists()` |

`default_table=` does not fail at once: unknown arguments go to the storage, so the error, `TypeError` from `json.dumps`, appears only at the first write.

`contains()` takes `doc_id=1`, not `doc_ids=[1]`.

In 4.9.0, `update(doc_ids=...)` and `remove(doc_ids=...)` skip IDs that do not exist. Before that they raised `KeyError`. Use the returned list to see what changed.
