# Examples

Two original examples and an [ARTEMIS guide](artemis-android/SKILL.md). The ARTEMIS CLI help and MCP tool discovery were tested on Windows. No device task was run.

| Skill | Source | Checked against the source | Run |
| --- | --- | --- | --- |
| [tinydb-json-database](tinydb-json-database/SKILL.md) | `msiemens/tinydb` v4.9.0 | yes | yes: every code block and nearly every pitfall, on Python 3.13 |
| [pup-html-extraction](pup-html-extraction/SKILL.md) | `ericchiang/pup` v0.4.0 | yes | no: written from the parser's source code only |

What the process found that a README summary would miss:

- **TinyDB.** The main branch documents Python 3.11+, but the released 4.9.0 supports 3.10. Changing a search result corrupts the next identical search. `default_table=` from version 3 is accepted silently and fails later, at the first write.
- **pup.** The README says that `json{}` prints an object for a single match; the code always prints an array. `.a.b` tests only `.a`. Most selectors that pup does not support match nothing and exit with 0.
- **Running it matters.** The first TinyDB draft had a regular expression example that matched nothing. Reading did not reveal it; running did.

Try one:

```bash
python3 skills/skillveriq/scripts/svq.py install examples/tinydb-json-database
```
