"""An agent as its own program: `python -m recalldesk judge --cmd "python examples/remote_agent.py"`.

It plays the reference `good` agent over JSON lines. Replace `good` with your own function.
"""

import json
import sys

from recalldesk.agents import good


def call(tool, arguments=None):
    print(json.dumps({"tool": tool, "arguments": arguments or {}}), flush=True)
    return json.loads(sys.stdin.readline())


good(json.loads(sys.stdin.readline()), call)
print(json.dumps({"done": True}), flush=True)
