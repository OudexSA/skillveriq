# Changelog

## Unreleased

Methods that exist nowhere in the repository are errors again when their class forwards unknown names with `__getattr__`, as TinyDB does. Before, an invented `db.find_one()` and a real `db.insert()` gave the same warning. Methods that may come from a base class outside the repository stay warnings. Unresolved warnings now name the class that defines the method, or say that none was found. If a class forwards to another package, confirm the name there and list it in `exceptions.json` or pass `--allow`.

## 1.1.0

Adds static signature resolution, source citations, six verification categories, paired evaluation, isolated examples, API comparisons, optional language parsers, pinned CI, package metadata and multi-agent diagnostics. Consumers of Studio should read sections instead of score.

## 1.0.0

First public release as SkillVeriq by Soheyb Aouadi. Includes source lookup, five installation targets, local Studio, optional MCP tools, audit scoring and three-way updates. The previous repo-to-skill paths are left untouched. Review and migrate older installations manually.
