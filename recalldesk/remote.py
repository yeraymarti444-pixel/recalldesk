"""Run an agent as a separate program, so it can touch the world only through the tools.

One JSON object per line. The agent reads {"type": "task", ...} once, then writes
{"tool": NAME, "arguments": {...}} and reads {"type": "observation", ...} for each call, and ends
with {"done": true}.
"""

from __future__ import annotations

import json
import subprocess
import threading

from .env import RecallDesk


def run_command(command: list[str], level: str, seed: int, timeout: float = 300) -> dict:
    env = RecallDesk(level, seed)
    task = env.reset()
    child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    clock = threading.Timer(timeout, child.kill)
    clock.start()

    def send(message: dict) -> None:
        child.stdin.write(json.dumps(message) + "\n")
        child.stdin.flush()

    try:
        send({"type": "task", **task})
        for line in child.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                message = None
            if not isinstance(message, dict):
                send({"type": "observation", "ok": False, "error": "send one JSON object per line"})
                continue
            if message.get("done"):
                break
            answer, over = env.step(message.get("tool"), message.get("arguments"))
            send({"type": "observation", **answer, "over": over})
            if over:
                break
    except (BrokenPipeError, OSError):
        pass  # the agent went away: grade what it left behind
    finally:
        clock.cancel()
        child.kill()
        child.wait()
    env.finish()
    return env.grade()
