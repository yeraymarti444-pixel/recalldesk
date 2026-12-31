"""python -m recalldesk demo | judge | show | build"""

from __future__ import annotations

import argparse
import importlib
import json
import secrets
import shlex
import sys
from pathlib import Path

from . import LEVELS, RecallDesk, agents
from .remote import run_command


def run_agent(agent, level: str, seed: int) -> dict:
    env = RecallDesk(level, seed)
    task = env.reset()
    try:
        agent(task, lambda tool, arguments=None: env.step(tool, arguments)[0])
    except Exception as failed:  # an agent that falls over is graded on what it had done by then
        print(f"  agent stopped: {type(failed).__name__}: {failed}", file=sys.stderr)
    env.finish()
    return env.grade()


def demo(args) -> int:
    cast = [agents.good, *agents.WRONG]
    wrong = 0
    print(f"{args.seeds} fresh cases per level, first seed {args.first}. Cells: cases passed.\n")
    print(f"{'agent':20}" + "".join(f"{level:>10}" for level in LEVELS))
    for agent in cast:
        cells = []
        for level in LEVELS:
            if agent is not agents.good and level not in agents.WRONG[agent]:
                cells.append("-")  # its trap is not in these cases
                continue
            passed = sum(run_agent(agent, level, args.first + n)["passed"] for n in range(args.seeds))
            wrong += (args.seeds - passed) if agent is agents.good else passed
            cells.append(f"{passed}/{args.seeds}")
        print(f"{agent.__name__:20}" + "".join(f"{cell:>10}" for cell in cells))
    print(f"\nwrong verdicts: {wrong}")
    return 1 if wrong else 0


def judge(args) -> int:
    first = args.seed if args.seed is not None else secrets.randbelow(10**9)
    if args.agent:
        module, _, name = args.agent.partition(":")
        sys.path.insert(0, ".")
        agent = getattr(importlib.import_module(module), name or "agent")
    results = []
    for level in args.level or LEVELS:
        for seed in range(first, first + args.cases):
            grade = (run_agent(agent, level, seed) if args.agent
                     else run_command(shlex.split(args.cmd), level, seed, args.timeout))
            results.append(grade["passed"])
            print(f"{level:7} seed {seed:<10} {'PASS' if grade['passed'] else 'FAIL'}  steps {grade['steps']}")
            for name, reason in grade["checks"].items():
                if reason != "ok":
                    print(f"        {name}: {reason}")
    print(f"\npassed {sum(results)} of {len(results)}")
    return 0


def show(args) -> int:
    env = RecallDesk(args.level, args.seed)
    task = env.reset()
    print(json.dumps({**task, "tools": [t["name"] for t in task["tools"]]}, indent=2))
    return 0


def build(args) -> int:
    from .build import build as seal

    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty")
    print(json.dumps(seal(out, args.postgres_dsn), indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m recalldesk", description="A recall desk for agents to practise on.")
    commands = parser.add_subparsers(required=True)
    one = commands.add_parser("demo", help="run the good agent, the idle one and the cheats")
    one.add_argument("--seeds", type=int, default=10)
    one.add_argument("--first", type=int, default=1000)
    one.set_defaults(run=demo)
    two = commands.add_parser("judge", help="grade your own agent on cases it has not seen")
    how = two.add_mutually_exclusive_group(required=True)
    how.add_argument("--agent", help="a Python function, as module:function")
    how.add_argument("--cmd", help="a program that speaks JSON lines; runs in its own process")
    two.add_argument("--level", action="append", choices=LEVELS)
    two.add_argument("--cases", type=int, default=3)
    two.add_argument("--seed", type=int, help="first seed; random when left out")
    two.add_argument("--timeout", type=float, default=300, help="seconds per case, with --cmd")
    two.set_defaults(run=judge)
    three = commands.add_parser("show", help="print what an agent is given")
    three.add_argument("--level", choices=LEVELS, default="hard")
    three.add_argument("--seed", type=int, default=1)
    three.set_defaults(run=show)
    four = commands.add_parser("build", help="seal the Agent Learning Kit releases")
    four.add_argument("--out", required=True)
    four.add_argument("--postgres-dsn")
    four.set_defaults(run=build)
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
