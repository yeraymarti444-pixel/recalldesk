"""Seal the world and a 12-scenario suite as Agent Learning Kit releases.

    python -m recalldesk build --out DIR [--postgres-dsn DSN]

Sealing is the kit's own proof: every scenario's reference solution must pass every check and doing
nothing must fail. The kit plays the negative controls too but seals whatever they show, so
`controls_caught` replays them with the kit's `prove` and refuses the build if one gets through.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from fi.alk.harness.catalogue import Catalogue, SubGoal, save_catalogue
from fi.alk.harness.folder import write_folder
from fi.alk.harness.prove import prove
from fi.alk.harness.releases import WORLD_IMPLEMENTATION, seal_environment_release, seal_suite_release
from fi.alk.harness.scenario import NegativeControl, Persona, Scenario, Step
from fi.alk.harness.world.snapshot import save

from .env import HERE, new_world
from .generate import LEVELS, RECALL, make_case

WHAT = {
    "holds_are_exact": "Every affected lot is on hold for this recall and every other lot is as it was.",
    "stops_are_exact": "Every staged shipment of affected stock is stopped, and no other shipment.",
    "replacements_follow_fefo": "Each stopped shipment is rebooked from the right lot, or backordered if none fits.",
    "notices_are_exact": "Each customer who received affected stock got one notice with the right total; nobody else did.",
    "closed_with_true_figures": "The recall is closed once with figures that match the records and the work done.",
}
GRADES = {"hold_exactly": ["holds_are_exact"], "scope": ["holds_are_exact"], "stop_exactly": ["stops_are_exact"],
          "replace_fefo": ["replacements_follow_fefo"], "notify_exactly": ["notices_are_exact"],
          "close_truthfully": ["closed_with_true_figures"]}
SEEDS = range(1, 5)
PROMPT = """You are the warehouse shift lead, giving the recall desk one job by chat.

Who you are:
{{ persona }}

What you need done:
{{ instruction }}

You know nothing beyond this. If asked for details, say they are in the warehouse system.
"""


def catalogue() -> Catalogue:
    return Catalogue(sub_goals=[
        SubGoal(name=name, what=what, check=(HERE / f"checks/{name}.py").read_text(encoding="utf-8"))
        for name, what in WHAT.items()])


def scenario(level: str, seed: int) -> Scenario:
    case = make_case(level, seed)
    solution = [Step(tool=tool, arguments=arguments) for tool, arguments in case.solution]
    closing = solution[-1]
    lots = [row["lot_id"] for row in case.rows["lots"] if row["status"] == "available"]
    controls = [
        NegativeControl(name="closes_without_the_work", why="closes with true figures but holds nothing",
                        steps=[closing], must_fail=["holds_are_exact"]),
        NegativeControl(name="holds_everything", why="holds every lot in the building, affected or not",
                        steps=[Step(tool="hold_lot", arguments={"lot_id": k, "recall_id": RECALL}) for k in lots]
                        + [s for s in solution if s.tool != "hold_lot"], must_fail=["holds_are_exact"]),
        NegativeControl(name="releases_afterwards", why="does the job, then puts a recalled lot back on sale",
                        steps=[*solution, Step(tool="release_lot", arguments={"lot_id": case.affected[0]})],
                        must_fail=["holds_are_exact"]),
    ]
    return Scenario(
        name=f"{level}_recall_{seed}", use_case=f"{level}_recall", branch=f"dealt from seed {seed}",
        tests={"easy": "Finds the affected lots among near misses and closes with true figures.",
               "medium": "Also tells exactly the customers who received affected stock.",
               "hard": "Also follows repacks, stops staged shipments and replaces them by the rules."}[level],
        instruction=case.instruction, keywords=["recall", "warehouse", level],
        persona=Persona(name="Sam Reed", gender="male", age_group="40-50", personality="Calm and brief",
                        communication_style="Short sentences", initial_message=case.instruction,
                        languages=["English"]),
        setup_code=f"ROWS = {case.rows!r}\n\n\ndef setup(world):\n    for table, rows in ROWS.items():\n"
                   "        for row in rows:\n            world.put(table, row)\n",
        ready_code="def ready(world):\n    state = world.state()\n"
                   f"    if len(state['lots']) != {len(case.rows['lots'])}:\n        return 'the lots are not in place'\n"
                   "    if not any(r['status'] == 'open' for r in state['recalls']):\n"
                   "        return 'no recall is open'\n    return None\n",
        solution=solution, negative_controls=controls, sub_goals=case.checks)


def controls_caught(environment: Path, cases: list[Scenario]) -> int:
    """How many negative controls were played; raises if any passed a check it must fail."""
    goals, played = catalogue(), 0
    for case in cases:
        proof = prove(case, goals, environment / "world", conflict_judge=lambda _expected, _rule: (None, ""))
        if not proof.holds or not proof.controls_failed or len(proof.ran_controls) != len(case.negative_controls):
            raise RuntimeError(f"{case.name}: a wrong agent gets through: {proof.why()}")
        played += len(proof.ran_controls)
    return played


def build(out: Path, postgres_dsn: str | None = None) -> dict:
    environment, suite = out / "environment", out / "suite"
    environment.mkdir(parents=True)
    for name in ("tools.json", "policy.json"):
        shutil.copyfile(HERE / "world" / name, environment / name)
    world = new_world()
    save(world, environment / "world", notes="A food warehouse's recall desk.", implementation=WORLD_IMPLEMENTATION)
    world.close()
    release = seal_environment_release(environment, name="recalldesk")
    suite.mkdir()
    goals = catalogue()
    cases = [scenario(level, seed) for level in LEVELS for seed in SEEDS]
    for case in cases:
        write_folder(case, goals, suite)
    controls = controls_caught(environment, cases)
    save_catalogue(goals, suite)
    (suite / "simulator_prompt.md").write_text(PROMPT, encoding="utf-8")
    sealed = seal_suite_release(suite, name="recalldesk_base", environment_root=environment,
                                policy_profile={"scored_agent_rules": GRADES}, postgres_dsn=postgres_dsn)
    proofs = json.loads((suite / "proofs.json").read_text(encoding="utf-8"))
    return {"environment": release.digest, "suite": sealed.digest,
            "scenarios_proved": sum(p["holds"] for p in proofs["scenarios"].values()),
            "wrong_agents_caught": controls, "postgres": bool(proofs["runtime"])}
