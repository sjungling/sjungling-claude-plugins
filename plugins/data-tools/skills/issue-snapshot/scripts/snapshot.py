"""Copy a GitHub Projects board column into SQLite and build a Datasette dashboard. Run with `uv run python`."""

import argparse
import json
import sqlite3
import subprocess
from pathlib import Path

QUERY = """query($endCursor:String,$q:String!,$owner:String!,$project:Int!){organization(login:$owner){projectV2(number:$project){
items(first:100,after:$endCursor,query:$q){pageInfo{hasNextPage endCursor} nodes{content{... on Issue{
number title body url state createdAt updatedAt repository{name} author{login} issueType{name}
labels(first:30){nodes{name}} assignees(first:10){nodes{login}} reactions{totalCount}
comments(first:50){totalCount nodes{author{login} createdAt body}}
issueFieldValues(first:10){nodes{... on IssueFieldSingleSelectValue{name field{... on IssueFieldSingleSelect{name}}}}}}}}}}}}"""

TABLES = """
DROP TABLE IF EXISTS items; DROP TABLE IF EXISTS comments;
CREATE TABLE items(issue TEXT PRIMARY KEY, repo TEXT, number INT, url TEXT, title TEXT, body TEXT, author TEXT,
  issue_type TEXT, priority TEXT, labels TEXT, customers TEXT, assignees TEXT, created_at TEXT, updated_at TEXT,
  comment_count INT, reactions INT, state TEXT);
CREATE TABLE comments(issue TEXT, author TEXT, created_at TEXT, body TEXT);
"""

CHARTS = {
    "by_type": ("Issues by type", "bar", "SELECT coalesce(issue_type, 'none') AS type, count(*) AS issues FROM items GROUP BY 1 ORDER BY 2 DESC", {"columns": "type", "rows": "issues"}),
    "by_priority": ("Issues by priority", "bar", "SELECT coalesce(priority, 'none') AS priority, count(*) AS issues FROM items GROUP BY 1 ORDER BY 1", {"columns": "priority", "rows": "issues"}),
    "all": ("All issues", "table", "SELECT issue, url, title, issue_type AS type, priority, customers, comment_count AS comments, "
            "CAST(julianday('now') - julianday(created_at) AS INT) AS age_days, "
            "CAST(julianday('now') - julianday(updated_at) AS INT) AS quiet_days FROM items ORDER BY priority, age_days DESC", {}),
    "unrated": ("Open Bugs with no priority", "table", "SELECT issue, url, title FROM items WHERE issue_type = 'Bug' AND priority IS NULL", {}),
}


def run(*args):
    return subprocess.run(args, capture_output=True, text=True, check=True).stdout


def fetch(args):
    out = run("gh", "api", "graphql", "--paginate", "-f", f"query={QUERY}", "-f", f"q=status:{args.status}", "-f", f"owner={args.owner}",
              "-F", f"project={args.project}", "--jq", ".data.organization.projectV2.items.nodes[].content")
    wanted = set(args.labels.split(",")) if args.labels else None
    db = sqlite3.connect(args.db)
    db.executescript(TABLES)
    for line in out.splitlines():
        c = json.loads(line)
        if not c or c["state"] != "OPEN":
            continue
        labels = [l["name"] for l in c["labels"]["nodes"]]
        if wanted and not wanted & set(labels):
            continue
        key = f"{c['repository']['name']}#{c['number']}"
        prio = next((v["name"] for v in c["issueFieldValues"]["nodes"] if v.get("field", {}).get("name") == args.priority_field), None)
        db.execute("INSERT INTO items VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            key, c["repository"]["name"], c["number"], c["url"], c["title"], c["body"], (c["author"] or {}).get("login"),
            (c["issueType"] or {}).get("name"), prio, json.dumps(labels),
            ", ".join(l[len(args.customer_prefix):] for l in labels if args.customer_prefix and l.startswith(args.customer_prefix)),
            ", ".join(a["login"] for a in c["assignees"]["nodes"]), c["createdAt"], c["updatedAt"],
            c["comments"]["totalCount"], c["reactions"]["totalCount"], c["state"]))
        db.executemany("INSERT INTO comments VALUES (?,?,?,?)", [
            (key, (m["author"] or {}).get("login"), m["createdAt"], m["body"]) for m in c["comments"]["nodes"]])
    db.commit()
    print(db.execute("SELECT count(*), sum(priority IS NULL), sum(issue_type='Bug') FROM items").fetchone(), "(issues, no priority, bugs)")


def dashboard(args):
    """Adds one dashboard to the metadata file and keeps everything else in it."""
    path = args.metadata
    meta = json.loads(path.read_text()) if path.exists() else {}
    db_name = args.db.stem
    charts = {key: {"title": title, "db": db_name, "library": library, "query": query, **({"library_options": opts} if opts else {})}
              for key, (title, library, query, opts) in CHARTS.items()}
    meta.setdefault("plugins", {}).setdefault("datasette-dashboards", {})[args.name] = {
        "title": args.title, "settings": {"allow_fullscreen": True},
        "layout": [["by_type", "by_priority"], ["unrated", "unrated"], ["all", "all"]], "charts": charts}
    path.write_text(json.dumps(meta, indent=1))
    print(f"serve with: uvx --with datasette-dashboards datasette serve {args.db} -m {path} -h 127.0.0.1 -p 8001")
    print(f"open http://127.0.0.1:8001/-/dashboards/{args.name}")


def main():
    parser = argparse.ArgumentParser(description="Copy one GitHub Projects column into SQLite. Read-only on GitHub.")
    sub = parser.add_subparsers(required=True)

    p = sub.add_parser("fetch", help="rebuild the items and comments tables from one board column")
    p.add_argument("--owner", required=True, help="organization that owns the project")
    p.add_argument("--project", type=int, required=True, help="project number")
    p.add_argument("--status", required=True, help="board column name")
    p.add_argument("--labels", default="", help="keep issues with any of these labels, comma-separated")
    p.add_argument("--customer-prefix", default="", help="label prefix that names a customer")
    p.add_argument("--priority-field", default="Priority", help="issue field that holds priority")
    p.add_argument("--db", type=Path, required=True, help="SQLite file to write")
    p.set_defaults(func=fetch)

    p = sub.add_parser("dashboard", help="add a Datasette dashboard to a metadata file")
    p.add_argument("--db", type=Path, required=True, help="SQLite file from fetch")
    p.add_argument("--metadata", type=Path, required=True, help="metadata JSON to update")
    p.add_argument("--name", default="board")
    p.add_argument("--title", default="Board snapshot")
    p.set_defaults(func=dashboard)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
