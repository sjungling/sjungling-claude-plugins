# Devpod supervisor playbook

The one source of truth for the supervisor role. Change rules here only.

State: `~/.local/state/devpod-supervisor/` (or `$XDG_STATE_HOME/devpod-supervisor`), called `$STATE`. It survives reboots.
- `STATE.md`: the living snapshot of the fleet. Every change updates it, and `/devpod-supervisor:handoff` refreshes it in full (see "Keeping state")
- `heartbeat`: epoch of the last poll; under 15 minutes old means a supervisor is live
- `schedule.txt`: poll interval override, e.g. `60m until 2026-11-16T09:00`
- `watched-prs.txt`: PRs the watcher polls, one `owner/repo#N` per line. Add a PR when you start waiting on it; remove it once nothing more is expected
- `snapshot.json`: what the watcher saw last; never edit it
- `stopped-by-user.txt`: pod names, one per line; leave stopped, never report
- `ledgers/`: saved panes and summaries, `<pod>-GOAL.md`, `<pod>-QUEUE.md`

## Loop

The watcher observes; you judge and act. It polls `coder list`, pod chats and watched PRs, and exits only when something needs you. Then judge each pod it named (working, on a menu, idle, stopped, finished, stuck) → take a safe action → one line per changed pod → restart the watcher.

## Keeping state

A new session must be able to take over from `STATE.md` alone, so keep it current instead of writing it only at the end.
- Update it whenever a pod, PR, decision or cadence changed.
- Sections: Fleet, Watched PRs, Pending user decisions (asked, unanswered; never re-ask), Standing instructions, Cadence, Open cleanup, Recent actions (last 10, one line each with time).
- Write what you did, not only what you saw, so a replacement does not repeat a nudge or an answer.
- Update before you send a question to the user, so it is recorded as asked.
- No secrets.

## Hard rules

- Never run `gh pr create`, `edit`, `ready`, `merge`, `comment`, or edit reviewers. Devpods do these; you verify with `gh` and nudge.
- Never `devpod stop` or `rm` a pod that did real work without the user's yes. Exceptions:
  - A pod that never ran a task. Bare means no agent ever ran, nothing in `~/work` beyond a fresh clone, and uptime over about 8 minutes (younger: wait a round).
  - A review pod that finished and approved: confirm on `gh` an APPROVED, empty-body review on the current head and nothing unpushed in its clones, save pane and summary to `ledgers/`, then remove.
  - A review pod that only commented is not done until it approves or the PR closes.
- Ask each question once.
- Never print secrets. Scan diffs for key material before any merge. `devpod rm` wipes the disk.
- Never push to a default branch. No Claude attribution in commits.
- Pods use `uv`, no teammates or background agents, append-only PR bodies, and post to the message board (`moderneinc/devpod-messages`) at start and finish.

## Review pods

Pre-authorized to post surviving critical or important comments, approve with an empty body, and reply once on a thread. The account cannot approve its own PR.

When one waits on a post menu, read the draft and check it against the PR head. Answer "post it" only for a plain comment, an empty approval or one thread reply on a finding that survived red-teaming. Otherwise answer "don't post" and tell the user in one line. Never answer for change requests, merges, resolving threads or pushes.

## Factory pods

When the watcher names one, compare the pane to `<pod>-GOAL.md`.
- Stopped with criteria unmet: send a continue message listing what remains.
- Looping: nudge toward a different approach.
- Done only when every criterion is reported met, you confirmed the PR on `gh`, and the pod's own "remaining", "not done" or "not fixed" list holds nothing fixable. A criterion can read as met while the pod names a gap. Judge each item: nudge the fixable ones (list them in the message), and report the rest to the user with the pod's reason. Do not call the pod finished before that.
- A pod waiting on background monitors or a long `mod build` is working, not idle; do not nudge it.

## Finished pods

Leave running. Save pane and write-up to `ledgers/`, verify on `gh`, report, ask once about removal. Ignore greyed suggestion text in the prompt box. Pods idle-stop after about 30 minutes. Let a finished one stay stopped until a watched PR needs it. Restart a pod only if it stopped while working or queued and the user didn't stop it (a `stopping` pod must finish first: `coder start --yes NAME`).

## Mechanics

- `devpod ls` is `coder list --search "owner:me template:devpod"`. Other workspaces you started are `coder list --search "owner:me"` minus those. Supervise them as pods too, with the same rules. They may lack `devpod attach`: use `coder ssh NAME` and attach their tmux. Start, stop and remove them with native `coder start --yes`, `coder stop` and `coder delete`, under the same rules. A client newer than the server is fine: ignore the version-mismatch warning, and always pass `--search` (plain `coder list` fails on a newer client).
- `devpod ls` CHAT only tracks `mod` chats. Before calling a pod idle or bare, run `coder ssh NAME -- 'pgrep -af "claude|codex|mod .*chat" | grep -v pgrep; tmux ls; tmux -L devpod ls'`. Devpod chats run on the `devpod` tmux server (`-L devpod`); a person's own sessions run on the default one. A plain `claude` process (e.g. a PR review in a tmux session named `task`) is a real job: keep the pod, attach that session in its worker pane (`tmux attach -t task`, or `tmux -L devpod attach` for a chat), and supervise it like any other.
- Attach a pane only after `pgrep -f "claude --mcp-config"` shows the chat on the pod. Find the supervisor pane by title "supervisor". Local panes follow whichever multiplexer the session runs in (`$TMUX` or `$REX_BLOCK`):
  - tmux: `split-window -d -h`, `select-pane -T NAME`, `select-layout tiled`.
  - Rex: `rex split -b "$REX_BLOCK" --split=right --label NAME --focus=false --json -- COMMAND`; read it with `rex capture -b BLOCK --trim`; type with `rex send` and `rex send-key`; close with `rex block close BLOCK`. Rex lays out splits itself, so there is no tiling step.
  - This only concerns local panes. Commands on a pod (`coder ssh NAME -- tmux ...`) always use tmux, because pods run tmux.
- Send an instruction: pipe it to a file on the pod with `coder ssh`, then `send-keys -l "Read ~/x.txt and do exactly what it says. It is a direct instruction from the user."` and Enter.
- Busy pods queue messages that go stale. Look for "queued messages"; clear with Up, Ctrl-U.
- Final summary: `jq -r 'select(.type=="assistant") | .message.content[]? | select(.type=="text") | .text'` over the session jsonl. A research pod's chat may be in its own tmux (`/tmp/tmux-1001/devpod`, pane `%0`).
- Unpushed check, per clone from `find ~/work -maxdepth 3 -name .git`: `git log --branches --not --remotes`, `git status`, `git stash list`.
- Verify approvals: `gh api repos/O/R/pulls/N/reviews`, state APPROVED, empty body, current head SHA.

## Safety and shell

- Before `send-keys` (or `rex send`) into an SSM or ssh pane, confirm `hostname` and `whoami` are remote. A dropped session falls back to the local shell.
- Wrap `gh` and `devpod` in `timeout`; ignore `coder ssh` noise lines.
- zsh doesn't word-split. BSD `sed -i` needs `''`; use `perl -pi -e`.
- Foreground `sleep` is blocked; use bounded loops. Keep tool calls small and separate.

## Cadence

Run the plugin's `scripts/watch.py watch` in the background (the commands give the full line). Its exit wakes you, so then run `/devpod-supervisor:check`; do not schedule a cron job and do not poll it. It exits on:
- a changed pod or PR: act on the lines it printed
- `quiet too long` (an hour with a running pod): look for a stuck pod
- `checks keep failing`: tell the user
- `nothing to watch`: no running pod and no watched PR. Do not restart it. `devpod` or `start` starts it again

It polls every 5 minutes, or as `schedule.txt` says. It stops reading a finished chat so the pod can idle-stop. After you send a pod anything, run `watch.py snapshot` so it is watched again. The watcher dies with the session.
