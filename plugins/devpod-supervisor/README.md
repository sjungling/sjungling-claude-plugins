# devpod-supervisor

Makes a Claude session the supervisor for your devpods: a script watches them and wakes it when something changes. It then nudges stuck ones, answers review prompts that fit the rules, and verifies results with `gh`.

## Commands

- `/devpod-supervisor:devpod` launches a review, research, factory, recipe-factory (`factory recipes`) or Dependabot-sweep devpod. `dependabot` alone finds open PRs across `moderneinc`; name another owner or specific repos to change that.
- `/devpod-supervisor:start` makes this session the supervisor and adopts a handoff.
- `/devpod-supervisor:check` handles what changed; run it when the watcher exits.
- `/devpod-supervisor:handoff` refreshes `STATE.md` in full, with what only this conversation knows.

The `devpod-inspector` agent is a read-only helper: it summarizes one pod and checks for unpushed work.

## Why commands, not an agent

The supervisor must own a terminal pane (tmux or Rex), be woken by a background job and talk to you across turns, so it lives in the main session.

## Taking over

`STATE.md` is updated whenever something changes, so a new session can usually just run `start`. Run `handoff` first when you can, to add standing instructions from the conversation. `start` refuses if a supervisor ran in the last 15 minutes; use `--force` to override.

State lives in `~/.local/state/devpod-supervisor/`. Rules live in `references/playbook.md`.

Needs `devpod`, `coder`, `gh`, `jq` and `uv`, and a session inside tmux (`$TMUX`) or Rex (`$REX_BLOCK`, with the `rex` CLI).

## Watcher

`scripts/watch.py` does the polling, so quiet periods cost no tokens. It exits when a pod or watched PR changes, after an hour of quiet, or when there is nothing left to watch.
