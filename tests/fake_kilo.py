#!/usr/bin/env python3
"""A stand-in for the `kilo` CLI used by the tests.

`kilo run …` replays one scripted session from $FAKE_KILO_SCRIPT (a JSON list;
one entry per invocation, consumed in order via a counter file):

    {"shell": ["bonsai checkpoint …"],   # commands run in --dir before emitting
     "events": [ {...}, … ],             # JSON events printed to stdout
     "exit": 0}

Every invocation's argv is appended to $FAKE_KILO_LOG. Other subcommands
(`daemon`, `session delete`, `--version`) answer minimally.
"""
import json
import os
import subprocess
import sys

args = sys.argv[1:]
log = os.environ.get("FAKE_KILO_LOG")
if log:
    with open(log, "a") as fh:
        fh.write(json.dumps(args) + "\n")

if args[:1] == ["--version"]:
    print("7.8.40")
    sys.exit(0)
if args[:1] == ["models"]:
    print("bonsai/bonsai-lite\nbonsai/bonsai-long\ncloud/big-model\nanthropic/claude-sonnet-4-5")
    sys.exit(0)
if args[:2] == ["debug", "config"]:
    # $FAKE_KILO_SANDBOX: JSON for the resolved `sandbox` block (default: on);
    # a kilo.json in the working directory is merged over it, like a project config.
    sandbox = json.loads(os.environ.get("FAKE_KILO_SANDBOX", '{"enabled": true}'))
    if os.path.exists("kilo.json"):
        sandbox.update(json.load(open("kilo.json")).get("sandbox") or {})
    print(json.dumps({"sandbox": sandbox, "remote_control": os.environ.get("FAKE_KILO_REMOTE") == "1"}))
    sys.exit(0)
if args[:1] == ["daemon"]:
    sys.exit(1)  # no daemon: the runner must fall back to standalone sessions
if args[:2] == ["session", "delete"]:
    sys.exit(0)
if args[:1] != ["run"]:
    sys.exit(0)

script = json.load(open(os.environ["FAKE_KILO_SCRIPT"]))
counter = os.environ["FAKE_KILO_SCRIPT"] + ".n"
n = int(open(counter).read()) if os.path.exists(counter) else 0
open(counter, "w").write(str(n + 1))
step = script[n] if n < len(script) else {"events": [], "exit": 0}

cwd = args[args.index("--dir") + 1] if "--dir" in args else "."
for cmd in step.get("shell", []):
    subprocess.run(cmd, shell=True, cwd=cwd, check=False)
sid = f"ses_test{n}"
for ev in step.get("events", []):
    ev.setdefault("sessionID", sid)
    print(json.dumps(ev), flush=True)
if step.get("sleep"):
    import time
    time.sleep(step["sleep"])  # a long-running session (killed by the caller's time limit)
sys.exit(step.get("exit", 0))
