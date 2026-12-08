# /// script
# requires-python = ">=3.10"
# ///
"""Polls devpods and watched PRs so the model only wakes when something changed.

snapshot [--all]  probe everything once and print what differs from last time
watch             poll until something needs the supervisor, print it and exit
interval          print the current poll interval in seconds
"""
import fcntl
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "devpod-supervisor"
ACTIVE = {"running", "starting", "pending", "stopping", "canceling"}
PANE = "tmux -L devpod capture-pane -p -t chat 2>/dev/null || true"
MAX_FAILURES = 3


def run(*cmd):
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def lines(name):
    path = STATE / name
    text = path.read_text() if path.exists() else ""
    return [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]


def chat_state(pane):
    tail = [line for line in pane.splitlines() if line.strip()][-40:]
    if not tail:
        return "no chat"
    text = "\n".join(tail)
    footer = next((line for line in reversed(tail) if "⏵⏵" in line), None)
    if footer is None:
        recent = "\n".join(tail[-15:])
        return "menu" if re.search(r"Enter to (confirm|select)|❯ \d+\. ", recent) else "no chat"
    if "Press up to edit queued messages" in text:
        return "queued"
    # A turn waiting on its own background job is still busy; telling them apart would wake on every switch.
    if "esc to interrupt" in footer or re.search(r"\b\d+ (shell|monitor|background task)s?\b", footer):
        return "working"
    finished = re.findall(r"· done (\d{1,2}:\d{2} [AP]M)", text)
    return f"done {finished[-1]}" if finished else "done"


def pod_lines(previous, probe_finished, failures):
    listing = run("coder", "list", "--search", "owner:me", "-o", "json")
    if listing is None:
        failures.append("coder list")
        return {k: v for k, v in previous.items() if k.startswith("pod ")}
    skip = set(lines("stopped-by-user.txt"))
    found = {}
    for workspace in json.loads(listing or "[]"):
        name, status = workspace["name"], workspace["latest_build"]["status"]
        if name in skip:
            continue
        key = f"pod {name}"
        old = previous.get(key, "")
        if status != "running":
            found[key] = status
        # ssh counts as activity, so leave a finished chat alone and let the pod idle-stop.
        elif not probe_finished and old.startswith("running, done"):
            found[key] = old
        else:
            pane = run("coder", "ssh", "--wait=no", name, "--", PANE)
            if pane is None:
                failures.append(f"ssh {name}")
                found[key] = old or "running, unreachable"
            else:
                found[key] = f"running, {chat_state(pane)}"
    return found


def checks(rollup):
    results = {c.get("conclusion") or c.get("state") or c.get("status") for c in rollup}
    if not results:
        return "none"
    if results & {"FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "STARTUP_FAILURE", "ACTION_REQUIRED"}:
        return "fail"
    return "pass" if results <= {"SUCCESS", "NEUTRAL", "SKIPPED"} else "pending"


def pr_lines(previous, failures):
    found = {}
    fields = "state,headRefOid,reviewDecision,mergeable,reviews,comments,statusCheckRollup"
    for ref in lines("watched-prs.txt"):
        key = f"pr {ref}"
        repo, _, number = ref.partition("#")
        output = run("gh", "pr", "view", number, "-R", repo, "--json", fields)
        if output is None:
            failures.append(f"gh {ref}")
            found[key] = previous.get(key, "unreachable")
            continue
        pr = json.loads(output)
        value = (f"{pr['state']} {pr['headRefOid'][:7]} review={pr['reviewDecision'] or 'none'} "
                 f"checks={checks(pr['statusCheckRollup'] or [])} "
                 f"reviews={len(pr['reviews'])} comments={len(pr['comments'])}")
        conflict = pr["mergeable"] == "CONFLICTING" or (
            pr["mergeable"] == "UNKNOWN" and previous.get(key, "").endswith(" conflict"))
        found[key] = value + " conflict" if conflict else value
    return found


def load():
    path = STATE / "snapshot.json"
    return json.loads(path.read_text()) if path.exists() else None


def collect(previous, probe_finished):
    failures = []
    current = {**pod_lines(previous, probe_finished, failures), **pr_lines(previous, failures)}
    partial = STATE / f"snapshot.{os.getpid()}.tmp"
    partial.write_text(json.dumps(current, indent=1, sort_keys=True))
    os.replace(partial, STATE / "snapshot.json")
    return current, failures


def diff(old, new):
    out = []
    for key in sorted(old.keys() | new.keys()):
        if key not in new:
            out.append(f"{key}: gone")
        elif key not in old:
            out.append(f"{key}: new, {new[key]}")
        elif old[key] != new[key]:
            out.append(f"{key}: {old[key]} -> {new[key]}")
    return out


def listed(current):
    return [f"{key}: {value}" for key, value in sorted(current.items())]


def interval():
    if "DEVPOD_WATCH_INTERVAL" in os.environ:
        return float(os.environ["DEVPOD_WATCH_INTERVAL"])
    for line in lines("schedule.txt"):
        match = re.match(r"(\d+)m until (\S+)", line)
        try:
            if match and datetime.fromisoformat(match[2]) > datetime.now():
                return int(match[1]) * 60
        except ValueError:
            pass
    return 300


def beat():
    (STATE / "heartbeat").write_text(f"{int(time.time())}\n")


def pause(seconds):
    while seconds > 0:
        beat()
        time.sleep(min(seconds, 300))
        seconds -= 300


def watch():
    lock = (STATE / "watch.lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("a watcher is already running")
        return
    max_quiet = float(os.environ.get("DEVPOD_WATCH_MAX_QUIET", 3600))
    started, failed_polls, idle_polls = time.monotonic(), 0, 0
    while True:
        beat()
        previous = load()
        current, failures = collect(previous or {}, probe_finished=previous is None)
        changes = diff(previous, current) if previous is not None else []
        active = any(k.startswith("pod ") and v.split(",")[0] in ACTIVE for k, v in current.items())
        idle = not failures and not active and not any(k.startswith("pr ") for k in current)
        failed_polls = failed_polls + 1 if failures else 0
        # A pod launched a moment ago is not listed yet, so give an empty fleet one more poll.
        idle_polls = idle_polls + 1 if idle else 0
        if changes:
            print("\n".join(changes))
        elif idle_polls >= 2:
            print("nothing to watch, so do not restart the watcher")
        elif failed_polls >= MAX_FAILURES:
            print(f"checks keep failing: {', '.join(failures)}")
        elif active and time.monotonic() - started >= max_quiet:
            current, _ = collect(current, probe_finished=True)
            print("\n".join(["quiet too long, take a look"] + listed(current)))
        else:
            pause(interval())
            continue
        return


def main(args):
    STATE.mkdir(parents=True, exist_ok=True)
    command = args[0] if args else ""
    if command == "watch":
        watch()
    elif command == "interval":
        print(f"{interval():g}")
    elif command == "snapshot":
        previous = load() or {}
        current, failures = collect(previous, probe_finished=True)
        if "--all" in args:
            print("\n".join(listed(current)) or "nothing to watch")
        else:
            print("\n".join(diff(previous, current)) or "no change")
        if failures:
            print(f"could not check: {', '.join(failures)}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
