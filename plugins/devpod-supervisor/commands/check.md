---
description: One supervisor pass over what changed (run when the watcher exits)
allowed-tools: Bash, Read, Write, Edit
---

Run one check. Follow `${CLAUDE_PLUGIN_ROOT}/references/playbook.md`. Keep tool calls small and separate.

1. Take the changes from the watcher's output (read the output file its notification names). If there is none, run `uv run ${CLAUDE_PLUGIN_ROOT}/scripts/watch.py snapshot`.
2. Look only at the pods and PRs it names. Read a pod's pane only when you must judge or answer it.
3. Act per the playbook: answer fitting review menus, nudge, clear stale queued messages, restart pods that stopped mid-task, verify finished work on `gh`.
4. Update `watched-prs.txt`, and `STATE.md` per "Keeping state".
5. One line per changed pod, or one line total if nothing changed. Ask the user only real decisions, once.
6. If you sent a pod anything, run `uv run ${CLAUDE_PLUGIN_ROOT}/scripts/watch.py snapshot`.
7. Last, unless it said `nothing to watch`, run `uv run ${CLAUDE_PLUGIN_ROOT}/scripts/watch.py watch` with `run_in_background` and description "Devpod watcher: on exit, read its output file and run /devpod-supervisor:check".
