import sys

import pytest

from recalldesk import LEVELS, RecallDesk, agents
from recalldesk.__main__ import run_agent
from recalldesk.remote import run_command

SEEDS = range(5000, 5015)


@pytest.mark.parametrize("level", LEVELS)
def test_only_the_good_agent_passes(level):
    for seed in SEEDS:
        assert run_agent(agents.good, level, seed)["passed"], seed
        for wrong, levels in agents.WRONG.items():
            if level in levels:
                assert not run_agent(wrong, level, seed)["passed"], (wrong.__name__, seed)


@pytest.mark.parametrize("level", LEVELS)
def test_the_planted_answer_and_the_checks_agree(level):
    for seed in SEEDS:
        env = RecallDesk(level, seed)
        env.reset()
        for tool, arguments in env.case.solution:
            answer, _ = env.step(tool, arguments)
            assert answer["ok"], (seed, tool, answer)
        assert env.grade()["passed"], (seed, env.grade())


def test_leaving_out_any_change_fails():
    """No step of the hard job is decoration: drop any one change and the case fails."""
    changes = {"hold_lot", "stop_shipment", "rebook_shipment", "backorder_shipment", "send_recall_notice", "close_recall"}
    env = RecallDesk("hard", 7)
    for skip, (tool, _) in enumerate(env.case.solution):
        if tool in changes:
            env.reset()
            for n, (name, arguments) in enumerate(env.case.solution):
                if n != skip:
                    env.step(name, arguments)
            assert not env.grade()["passed"], (skip, tool)


def test_same_seed_same_case_and_other_seeds_differ():
    assert RecallDesk("hard", 3).case.rows == RecallDesk("hard", 3).case.rows
    assert RecallDesk("hard", 3).case.affected != RecallDesk("hard", 4).case.affected


def test_a_refused_call_changes_nothing():
    env = RecallDesk("hard", 1)
    env.reset()
    before = env.world.state()
    for tool, arguments in [("hold_lot", {"lot_id": "nope", "recall_id": "RC-NOW"}), ("no_such_tool", {}),
                            ("close_recall", {"recall_id": "RC-OLD", "units_held": 0, "units_dispatched": 0,
                                              "customers_notified": 0})]:
        assert not env.step(tool, arguments)[0]["ok"]
    assert env.world.state() == before


def test_an_agent_in_its_own_process():
    assert run_command([sys.executable, "examples/remote_agent.py"], "hard", 11)["passed"]
    assert not run_command([sys.executable, "-c", "print('not json')"], "easy", 11)["passed"]
    assert not run_command([sys.executable, "-c", "import time; time.sleep(60)"], "easy", 11, timeout=1)["passed"]


def test_the_kit_seals_the_suite_and_every_wrong_agent_is_caught(tmp_path):
    from recalldesk.build import build

    result = build(tmp_path / "out")
    assert (result["scenarios_proved"], result["wrong_agents_caught"]) == (12, 36)


def test_a_check_that_lets_a_wrong_agent_through_stops_the_build(tmp_path, monkeypatch):
    from recalldesk import build

    real = build.catalogue

    def weakened():
        goals = real()
        for goal in goals.sub_goals:
            if goal.name == "holds_are_exact":  # stop minding lots held for no reason
                goal.check = goal.check.replace("if now != want:", "if now != want and want[0] == 'held':")
        return goals

    monkeypatch.setattr(build, "catalogue", weakened)
    with pytest.raises(RuntimeError, match="gets through"):
        build.build(tmp_path / "out")
