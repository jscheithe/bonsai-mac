#!/usr/bin/env python3
"""A stand-in for the `pi` CLI in JSON mode, used by the tests.

Replays one scripted session per invocation from ~/.fake-pi/script.json (a JSON
list, consumed in order via a counter file; bonsai passes Pi a filtered environment,
so the fake finds its files through HOME):

    {"shell": ["bonsai checkpoint …"],   # commands run in the working directory first
     "total": 16000,                      # the context after the assistant's step
     "error": "",                         # an assistant message that failed with this text
     "await_steer": false,                # RPC mode: wait for a steer record after the tool call
     "hang": false,                       # RPC mode: then start a bash call that never ends, until
                                          # an abort record (like Pi, it kills the call's process)
     "exit": 0}

In RPC mode (`--mode rpc`, what bonsai uses) the prompt arrives on stdin, there is no
session header, and the fake exits once stdin closes after `agent_settled`, like Pi.

Every invocation's argv is appended to ~/.fake-pi/pi.log.
"""
import json
import os
import subprocess
import sys
import time

args = sys.argv[1:]
home = os.path.join(os.environ["HOME"], ".fake-pi")
log = os.path.join(home, "pi.log")
if log:
    with open(log, "a") as fh:
        fh.write(json.dumps(args) + "\n")
if args[:1] == ["--version"]:
    print("1.8.0")
    sys.exit(0)

script = json.load(open(os.path.join(home, "script.json")))
counter = os.path.join(home, "script.json.n")
n = int(open(counter).read()) if os.path.exists(counter) else 0
open(counter, "w").write(str(n + 1))
step = script[n] if n < len(script) else {}
rpc = "rpc" in args
if rpc:
    first = json.loads(sys.stdin.readline())
    assert first.get("type") == "prompt", first
    with open(os.path.join(home, "prompts.txt"), "a") as fh:
        fh.write(first.get("message", "").replace("\n", " ") + "\n")
    print(json.dumps({"type": "response", "command": "prompt", "success": True,
                      "data": {"disposition": "started"}}), flush=True)
for cmd in step.get("shell", []):
    subprocess.run(cmd, shell=True, check=False)

sid = args[args.index("--session-id") + 1] if "--session-id" in args else f"s{n}"
now = int(time.time() * 1000)


def emit(ev):
    print(json.dumps(ev), flush=True)


if not rpc:
    emit({"type": "session", "id": sid, "timestamp": "2026-12-07T10:00:00Z"})
emit({"type": "message_end", "message": {"role": "user", "content": [{"type": "text", "text": "prompt"}]}})
total = int(step.get("total", 16000))
emit({"type": "message_start", "message": {"role": "assistant"}})
emit({"type": "message_end", "message": {
    "role": "assistant", "timestamp": now, "stopReason": "toolUse",
    "content": [{"type": "thinking", "thinking": "plan"}],
    "usage": {"input": 100, "output": 100, "cacheRead": total - 200, "cacheWrite": 0, "totalTokens": total}}})
emit({"type": "tool_execution_start", "toolCallId": "c1", "toolName": "bash",
      "args": {"command": "bonsai checkpoint"}})
emit({"type": "tool_execution_end", "toolCallId": "c1", "toolName": "bash", "isError": False,
      "result": {"content": [{"type": "text", "text": "ok"}], "details": {"exitCode": 0}}, "timestamp": now})
if rpc and step.get("await_steer"):
    import select
    open(os.path.join(home, "waiting"), "w").close()
    ready, _, _ = select.select([sys.stdin], [], [], 20)
    if not ready:
        print("no steer arrived", file=sys.stderr)
        sys.exit(3)
    record = json.loads(sys.stdin.readline())
    assert record.get("type") == "steer", record
    with open(os.path.join(home, "steered.txt"), "a") as fh:
        fh.write(record["message"] + "\n")
    emit({"type": "message_end", "message": {"role": "user", "timestamp": now,
                                             "content": [{"type": "text", "text": record["message"]}]}})
    emit({"type": "message_end", "message": {
        "role": "assistant", "timestamp": now, "stopReason": "stop", "content": [{"type": "text", "text": "ok"}],
        "usage": {"input": 10, "output": 5, "cacheRead": total, "cacheWrite": 0, "totalTokens": total + 15}}})
if rpc and step.get("hang"):
    emit({"type": "tool_execution_start", "toolCallId": "c2", "toolName": "bash",
          "args": {"command": "sqlite3 velo.db < reports/03_revenue_by_month.sql"}})
    child = subprocess.Popen(["sleep", "60"], start_new_session=True)   # Pi's bash runs detached
    open(os.path.join(home, "hung.pid"), "w").write(str(child.pid))
    import signal

    def stop(*_):       # like Pi: SIGTERM kills the detached children it tracks
        child.kill()
        child.wait()
        sys.exit(143)
    signal.signal(signal.SIGTERM, stop)
    record = json.loads(sys.stdin.readline() or "{}")
    with open(os.path.join(home, "commands.txt"), "a") as fh:
        fh.write(json.dumps(record) + "\n")
    if record.get("type") == "abort":
        child.kill()
        child.wait()
        emit({"type": "tool_execution_end", "toolCallId": "c2", "toolName": "bash", "isError": True,
              "result": {"content": [{"type": "text", "text": "Command aborted"}]}, "timestamp": now})
if step.get("error"):
    emit({"type": "message_end", "message": {
        "role": "assistant", "timestamp": now, "stopReason": "error", "errorMessage": step["error"],
        "content": [], "usage": {"input": 0, "output": 0, "totalTokens": 0}}})
if rpc:
    emit({"type": "agent_settled", "aborted": False})
    sys.stdin.read()        # Pi exits once bonsai closes stdin
sys.exit(step.get("exit", 0))
