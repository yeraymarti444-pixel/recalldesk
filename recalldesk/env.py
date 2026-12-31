"""One episode: a fresh world from the kit's engine, tools in, observations out, graded at the end."""

from __future__ import annotations

import functools
import json
import tempfile
from pathlib import Path

from fi.alk.harness.releases import world_tool_specs
from fi.alk.harness.world.runtime import GeneratedWorld

from .generate import make_case

HERE = Path(__file__).parent
MAX_STEPS = 120


def handlers() -> dict[str, str]:
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted((HERE / "world/handlers").glob("*.py"))}


def tools() -> list[dict]:
    return json.loads((HERE / "world/tools.json").read_text(encoding="utf-8"))


def agent_rules() -> list[str]:
    rules = json.loads((HERE / "world/policy.json").read_text(encoding="utf-8"))["rules"]
    return [rule["text"] for rule in rules]


@functools.cache
def _specs() -> list[dict]:
    with tempfile.TemporaryDirectory() as scratch:
        (Path(scratch) / "tools.json").write_text((HERE / "world/tools.json").read_text(encoding="utf-8"))
        return world_tool_specs(scratch)


def new_world() -> GeneratedWorld:
    """The empty warehouse on the kit's own engine."""
    world = GeneratedWorld(":memory:", kind="sqlite")
    world.name = "recalldesk"
    world.store.apply((HERE / "world/world.sql").read_text(encoding="utf-8"))
    world.handlers = handlers()
    world.tools = _specs()
    world.isolated = True  # each call is one transaction, run by the kit outside this process
    return world


@functools.cache
def _check(name: str):
    scope: dict = {}
    exec(compile((HERE / f"checks/{name}.py").read_text(encoding="utf-8"), name, "exec"), scope)
    return scope["check"]


class RecallDesk:
    """`reset()` returns the task; `step(tool, arguments)` returns (observation, done); `grade()` scores."""

    def __init__(self, level: str = "easy", seed: int = 0, max_steps: int = MAX_STEPS) -> None:
        self.case, self.max_steps, self.world = make_case(level, seed), max_steps, None

    def reset(self) -> dict:
        if self.world is not None:
            self.world.close()
        self.world, self.steps, self.done = new_world(), 0, False
        for table, rows in self.case.rows.items():
            for row in rows:
                self.world.put(table, row)
        self.world.calls = []
        return {"instruction": self.case.instruction, "rules": agent_rules(), "tools": tools(),
                "max_steps": self.max_steps}

    def step(self, tool: str, arguments: dict | None = None) -> tuple[dict, bool]:
        if self.done:
            return {"ok": False, "error": "the episode is over"}, True
        self.steps += 1
        call = self.world.call(str(tool), arguments if isinstance(arguments, dict) else {})
        self.done = self.steps >= self.max_steps
        return ({"ok": True, "result": call.result} if call.ok else {"ok": False, "error": call.error}), self.done

    def finish(self) -> None:
        self.done = True

    def grade(self) -> dict:
        """Pass or fail from the final records. What the agent said is never read. `reward` is 1 or 0;
        `progress` (the share of checks met) is a diagnostic and earns nothing."""
        why = {name: _check(name)(self.world, self.world.calls) for name in self.case.checks}
        met = sum(reason is None for reason in why.values())
        return {"passed": met == len(why), "reward": float(met == len(why)), "progress": round(met / len(why), 2),
                "steps": self.steps, "checks": {k: v or "ok" for k, v in why.items()}}
