---
name: issue-snapshot
description: Use when asked to copy a GitHub Projects board column (such as a backlog or triage column) into SQLite, count issues by type, priority or customer, find issues with no priority, or open a Datasette dashboard of a board. Also use for any read-only analysis of a whole board column that needs more than a quick `gh` list, even if the user does not mention SQLite.
argument-hint: "<owner> <project number> <board column> [db file]"
---

# Issue snapshot

Arguments: the org, the project number and the board column, then optionally the SQLite file. If any is missing, ask.

Copy one board column into a SQLite file, then query it or open a dashboard. Read-only on GitHub.

Needs `gh` (logged in with project read access) and `uv`. Nothing in the script names an org, project or label. Ask the user for each value.

```bash
S="uv run python -I <skill dir>/scripts/snapshot.py"
```

## Steps

1. **Fetch.** `$S fetch --owner <org> --project <number> --status <column> --db <file>.db`
   - `--labels a,b` keeps issues that have any of those labels.
   - `--customer-prefix customer-` turns labels with that prefix into a `customers` column.
   - `--priority-field Priority` names the GitHub issue field that holds priority.
   - It rebuilds the `items` and `comments` tables each run, so put your own tables in the same file under other names.
2. **Query.** `items` has one row per open issue: issue, url, title, body, author, issue_type, priority, labels, customers, assignees, created_at, updated_at, comment_count, reactions. `comments` has the first 50 comments per issue. Use `sqlite3`.
3. **Dashboard.** `$S dashboard --db <file>.db --metadata <file>.json --name board`. It adds one dashboard to the metadata file and keeps what is already there. It prints the serve command, which uses `uvx` to fetch Datasette. Datasette reads the metadata file only at start, so restart it after each change.

Embeddings and themes are not included, since they need a local model. Add them as extra tables if needed.
