import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "watch.py"

RULE = "─" * 40
WORKING = f"● Running tests\n✽ Cascading… (4m 3s · ↓ 2k tokens)\n{RULE}\n❯ \n{RULE}\n  ⏵⏵ bypass permissions on (shift+tab to cycle) · esc to interrupt\n"
DONE = f"● Merged.\n✻ Baked for 3m 1s · done 11:23 PM\n{RULE}\n❯ check main's status\n{RULE}\n  ⏵⏵ bypass permissions on (shift+tab to cycle)\n"
WAITING = f"✻ Churned for 23s · done 11:30 PM · 1 monitor still running\n{RULE}\n❯ \n{RULE}\n  ⏵⏵ bypass permissions on · 1 monitor · ↓ to manage\n"
QUEUED = f"  ⎿  Queued · ctrl+x ctrl+s to send now\n{RULE}\n❯ Press up to edit queued messages\n{RULE}\n  ⏵⏵ bypass permissions on · esc to interrupt\n"
MENU = "  Autocompact now defaults to 400k tokens\n  ❯ Apply (all models)\n    Keep current settings\n  Enter to confirm · Esc to close\n"

CODER = """#!{python}
import json, os, sys
fake = os.environ["FAKE"]
args = sys.argv[1:]
with open(fake + "/calls", "a") as log:
    log.write("coder " + " ".join(args) + "\\n")
if os.path.exists(fake + "/coder-fails"):
    sys.exit(1)
if args[0] == "list":
    print(open(fake + "/pods.json").read())
else:
    name = [a for a in args[1:] if not a.startswith("-")][0]
    path = fake + "/pane-" + name
    if not os.path.exists(path):
        sys.exit(1)
    print(open(path).read())
"""

GH = """#!{python}
import os, sys
fake = os.environ["FAKE"]
args = sys.argv[1:]
number, repo = args[2], args[args.index("-R") + 1]
path = fake + "/pr-" + repo.replace("/", "_") + "-" + number
print("hint: noise", file=sys.stderr)
if not os.path.exists(path):
    sys.exit(1)
print(open(path).read())
"""


class Fleet:
    def __init__(self, root: Path):
        self.fake = root / "fake"
        self.state = root / "state" / "devpod-supervisor"
        bin_dir = root / "bin"
        for d in (self.fake, self.state, bin_dir):
            d.mkdir(parents=True)
        for name, body in (("coder", CODER), ("gh", GH)):
            stub = bin_dir / name
            stub.write_text(body.replace("{python}", sys.executable))
            stub.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "FAKE": str(self.fake),
            "XDG_STATE_HOME": str(root / "state"),
            "DEVPOD_WATCH_INTERVAL": "0.05",
            "DEVPOD_WATCH_MAX_QUIET": "30",
        }
        self.pods({})

    def pods(self, statuses: dict, panes: dict | None = None):
        listing = [{"name": n, "latest_build": {"status": s}} for n, s in statuses.items()]
        (self.fake / "pods.json").write_text(json.dumps(listing))
        for name, text in (panes or {}).items():
            (self.fake / f"pane-{name}").write_text(text)

    def watch_pr(self, ref: str):
        with (self.state / "watched-prs.txt").open("a") as f:
            f.write(ref + "\n")

    def pr(self, ref: str, **fields):
        repo, number = ref.split("#")
        data = {
            "state": "OPEN",
            "headRefOid": "abcdef1234",
            "reviewDecision": "",
            "mergeable": "MERGEABLE",
            "reviews": [],
            "comments": [],
            "statusCheckRollup": [],
            **fields,
        }
        (self.fake / f"pr-{repo.replace('/', '_')}-{number}").write_text(json.dumps(data))

    def run(self, *args, **env) -> str:
        done = subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            env={**self.env, **env}, capture_output=True, text=True, timeout=20,
        )
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    def start_watch(self, **env):
        return subprocess.Popen(
            [sys.executable, str(SCRIPT), "watch"],
            env={**self.env, **env}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )

    def ssh_calls(self) -> int:
        calls = self.fake / "calls"
        return sum(" ssh " in line for line in calls.read_text().splitlines())


@pytest.fixture
def fleet(tmp_path):
    return Fleet(tmp_path)


@pytest.mark.parametrize("pane, state", [
    (WORKING, "working"),
    (DONE, "done 11:23 PM"),
    (WAITING, "working"),
    (QUEUED, "queued"),
    (MENU, "menu"),
])
def test_snapshot_reads_chat_state_from_pane(fleet, pane, state):
    fleet.pods({"a": "running"}, {"a": pane})
    assert fleet.run("snapshot", "--all") == f"pod a: running, {state}"


def test_snapshot_prints_only_what_changed(fleet):
    fleet.pods({"a": "running", "b": "running"}, {"a": WORKING, "b": WORKING})
    fleet.run("snapshot")
    assert fleet.run("snapshot") == "no change"
    fleet.pods({"a": "running", "b": "running"}, {"b": DONE})
    assert fleet.run("snapshot") == "pod b: running, working -> running, done 11:23 PM"


def test_snapshot_reports_added_and_removed_pods(fleet):
    fleet.pods({"a": "stopped"})
    fleet.run("snapshot")
    fleet.pods({"b": "stopped"})
    assert fleet.run("snapshot").splitlines() == ["pod a: gone", "pod b: new, stopped"]


def test_stopped_pods_are_not_probed(fleet):
    fleet.pods({"a": "stopped"})
    fleet.run("snapshot")
    assert fleet.ssh_calls() == 0


def test_pods_stopped_by_user_are_ignored(fleet):
    (fleet.state / "stopped-by-user.txt").write_text("a\n")
    fleet.pods({"a": "stopped"})
    assert fleet.run("snapshot", "--all") == "nothing to watch"


def test_snapshot_summarises_watched_pr(fleet):
    fleet.watch_pr("o/r#7")
    fleet.pr("o/r#7", reviewDecision="APPROVED", mergeable="CONFLICTING", reviews=[1, 2],
             statusCheckRollup=[{"conclusion": "SUCCESS"}, {"status": "IN_PROGRESS", "conclusion": ""}])
    assert fleet.run("snapshot", "--all") == (
        "pr o/r#7: OPEN abcdef1 review=APPROVED checks=pending reviews=2 comments=0 conflict")


def test_unknown_mergeability_keeps_the_last_answer(fleet):
    fleet.watch_pr("o/r#7")
    fleet.pr("o/r#7", mergeable="CONFLICTING")
    fleet.run("snapshot")
    fleet.pr("o/r#7", mergeable="UNKNOWN")
    assert fleet.run("snapshot") == "no change"


def test_failed_calls_keep_the_last_value(fleet):
    fleet.pods({"a": "running"}, {"a": WORKING})
    fleet.watch_pr("o/r#7")
    fleet.pr("o/r#7")
    fleet.run("snapshot")
    (fleet.fake / "coder-fails").touch()
    (fleet.fake / "pr-o_r-7").unlink()
    assert fleet.run("snapshot").splitlines() == ["no change", "could not check: coder list, gh o/r#7"]


def test_watch_exits_when_there_is_nothing_to_watch(fleet):
    fleet.pods({"a": "stopped"})
    assert fleet.run("watch").startswith("nothing to watch")


def test_watch_stays_quiet_until_something_changes(fleet):
    fleet.pods({"a": "running"}, {"a": WORKING})
    fleet.run("snapshot")
    watcher = fleet.start_watch()
    time.sleep(0.5)
    assert watcher.poll() is None
    fleet.pods({"a": "running"}, {"a": MENU})
    out, _ = watcher.communicate(timeout=10)
    assert out.strip() == "pod a: running, working -> running, menu"


def test_watch_stops_probing_a_finished_chat(fleet):
    fleet.pods({"a": "running"}, {"a": DONE})
    fleet.run("snapshot")
    before = fleet.ssh_calls()
    watcher = fleet.start_watch()
    time.sleep(0.5)
    watcher.kill()
    watcher.communicate()
    assert fleet.ssh_calls() == before


def test_watch_wakes_after_a_long_quiet_spell(fleet):
    fleet.pods({"a": "running"}, {"a": WORKING})
    fleet.run("snapshot")
    out = fleet.run("watch", DEVPOD_WATCH_MAX_QUIET="0.3")
    assert out.splitlines() == ["quiet too long, take a look", "pod a: running, working"]


def test_watch_gives_up_after_repeated_failures(fleet):
    fleet.pods({"a": "running"}, {"a": WORKING})
    fleet.run("snapshot")
    (fleet.fake / "coder-fails").touch()
    assert fleet.run("watch").startswith("checks keep failing")


def test_second_watcher_refuses_to_start(fleet):
    fleet.pods({"a": "running"}, {"a": WORKING})
    fleet.run("snapshot")
    first = fleet.start_watch()
    time.sleep(0.5)
    try:
        assert fleet.run("watch") == "a watcher is already running"
    finally:
        first.kill()
        first.communicate()


def test_watch_writes_the_heartbeat(fleet):
    fleet.run("watch")
    assert time.time() - int((fleet.state / "heartbeat").read_text()) < 60


@pytest.mark.parametrize("until, seconds", [("2999-01-01T09:00", "3600"), ("2000-01-01T09:00", "300")])
def test_schedule_override_sets_the_interval_until_it_ends(fleet, until, seconds):
    (fleet.state / "schedule.txt").write_text(f"60m until {until}\n")
    env = {k: v for k, v in fleet.env.items() if k != "DEVPOD_WATCH_INTERVAL"}
    done = subprocess.run([sys.executable, str(SCRIPT), "interval"], env=env, capture_output=True, text=True)
    assert done.stdout.strip() == seconds


def test_watch_waits_one_poll_for_a_just_launched_pod(fleet):
    watcher = fleet.start_watch(DEVPOD_WATCH_INTERVAL="1.5")
    time.sleep(0.7)
    fleet.pods({"a": "starting"})
    out, _ = watcher.communicate(timeout=10)
    assert out.strip() == "pod a: new, starting"


def test_watch_ignores_a_busy_chat_moving_to_a_background_job_and_back(fleet):
    fleet.pods({"a": "running"}, {"a": WORKING})
    fleet.run("snapshot")
    watcher = fleet.start_watch()
    for pane in (WAITING, WORKING):
        fleet.pods({"a": "running"}, {"a": pane})
        time.sleep(0.5)
    try:
        assert watcher.poll() is None
    finally:
        watcher.kill()
        watcher.communicate()


def test_unreadable_schedule_falls_back_to_the_default(fleet):
    (fleet.state / "schedule.txt").write_text("60m until monday\n")
    env = {k: v for k, v in fleet.env.items() if k != "DEVPOD_WATCH_INTERVAL"}
    done = subprocess.run([sys.executable, str(SCRIPT), "interval"], env=env, capture_output=True, text=True)
    assert done.stdout.strip() == "300"
