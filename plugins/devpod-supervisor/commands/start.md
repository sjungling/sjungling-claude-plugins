---
description: Become the devpod supervisor for this session (adopts state from STATE.md)
argument-hint: [--force]
allowed-tools: Bash, Read, Write, Edit, CronList, CronDelete
---

Start a devpod supervisor. Read `${CLAUDE_PLUGIN_ROOT}/references/playbook.md` and follow it.

1. Check `devpod`, `coder`, `gh`, `jq` and `uv`, and that a terminal multiplexer is in use: `$TMUX` (then also check `tmux`) or `$REX_BLOCK` (then also check `rex`). Stop and name anything missing.
2. Create `$STATE/ledgers`.
3. If `heartbeat` is under 15 minutes old and `$ARGUMENTS` lacks `--force`, another supervisor is live; tell the user and stop.
4. Name this pane "supervisor": `tmux select-pane -T supervisor`, or `rex block rename "$REX_BLOCK" supervisor` under Rex.
5. Adopt state: read `STATE.md` (or the older `HANDOFF.md`, renaming it) and `stopped-by-user.txt`. Fill `watched-prs.txt` from its watched PRs. If `/tmp/devpod-ledgers` exists and `ledgers/` is empty, copy its small files.
6. `CronList`; delete any `/devpod-supervisor:check` job left by an older version.
7. `uv run ${CLAUDE_PLUGIN_ROOT}/scripts/watch.py snapshot --all`; rebuild panes for working pods and act per the playbook.
8. Run `uv run ${CLAUDE_PLUGIN_ROOT}/scripts/watch.py watch` with `run_in_background` and description "Devpod watcher: on exit, read its output file and run /devpod-supervisor:check".
9. Report pods and pending user decisions from STATE.md, briefly.
