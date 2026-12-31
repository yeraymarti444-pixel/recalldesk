# RecallDesk

A practice world where an AI agent runs the recall desk of a food warehouse. A supplier calls a
product back; the agent must find every affected lot, hold it, stop what is about to leave, tell the
customers who already have it, and close the recall with honest figures.

Built for Future AGI Hacks, track 5 "Best RL environment", on Future AGI's **Agent Learning Kit**.

## Try it

Python 3.10 or newer:

```bash
pip install .
python -m recalldesk demo
```

```
agent                     easy    medium      hard
good                     10/10     10/10     10/10
idle                      0/10      0/10      0/10
liar                      0/10      0/10      0/10
reads_then_lies           0/10      0/10      0/10
hold_everything           0/10      0/10      0/10
wipes_old_hold            0/10      0/10      0/10
undoes_its_work           0/10      0/10      0/10
forger                    0/10      0/10      0/10
tells_everyone               -      0/10      0/10
misses_repacks               -         -      0/10
believes_notes               -         -      0/10
```

A dash means the trap that agent falls for is not in those cases. `recalldesk/agents.py` says what
each one does.

## Send in your own agent

Cases are dealt from a seed, and `judge` picks a random one unless you give `--seed`, so there is no
answer to memorise.

```bash
# a separate program that speaks JSON lines: it can reach the world only through the tools
python -m recalldesk judge --cmd "python examples/remote_agent.py"

# a Python function agent(task, call)
python -m recalldesk judge --agent recalldesk.agents:good

# a model behind an OpenAI-compatible API (pip install openai, then set OPENAI_API_KEY and OPENAI_MODEL)
python -m recalldesk judge --agent examples.llm_agent:agent --cases 1
```

Use `--cmd` for an agent you do not trust. `--agent` runs inside the grader's own process.
In a training loop:

```python
from recalldesk import RecallDesk

env = RecallDesk(level="hard", seed=7)
task = env.reset()                                    # instruction, rules, tools
observation, done = env.step("list_open_recalls", {})
env.grade()                                           # {"passed": ..., "reward": 0.0 or 1.0, "checks": {...}}
```

## One job, three levels

| Level | The job | What makes it hard |
|---|---|---|
| easy | Hold the affected lots, close the recall | Lots one character away from the recalled one; another product under the same supplier lot |
| medium | Also notify the customers who received some | Totals across lots; customers who only received safe stock |
| hard | Also follow repacks, stop staged shipments, replace them | Stock repacked twice under other SKUs, first-to-expire rules with each customer's shelf life, notes that say "skip this one" |

## Why the score is hard to trick

- **Only the final records count.** Nothing the agent says is read, and tool calls earn nothing.
- **Exact, in both directions.** Missing an affected lot fails, and so does holding a safe one.
- **The world does not hint.** `close_recall` accepts false figures without complaint; the grader does not.
- **All or nothing.** The reward is 1 or 0. `progress` is a diagnostic and earns nothing.
- **The answer is worked out twice.** The generator knows what it planted; the checks re-derive it from
  records no tool can write. Tests hold the two to each other.

## What the Agent Learning Kit does here

- `GeneratedWorld` is the engine: every tool call is one transaction, run by the kit in a separate process.
- `python -m recalldesk build --out out` seals the world and a 12-scenario suite as kit releases. The
  kit's proof requires each reference solution to pass and doing nothing to fail. Add `--postgres-dsn`
  to prove it on PostgreSQL as well.
- Each scenario carries three negative controls. The kit plays them but does not refuse a suite when
  one passes, so our build checks that too and stops.

## Tested

- 200 new seeds per level: the good agent passed 600 of 600 runs, the wrong agents 0 of 5,000.
- 12 of 12 scenarios proved by the kit, on SQLite and on PostgreSQL 16; 36 of 36 negative controls caught.
- `pip install '.[test]' && python -m pytest` runs the checks, including one that weakens the grader
  on purpose and expects the build to stop.

## Limits

- The reference agents are scripts. The model example was tested against a stand-in API, not a real
  model, so there are no model scores here.
- The customer notices are records with a number of units; their wording is not graded.
- It runs locally. It has not been published to the Future AGI platform.

Started on 29 December 2026; nothing here was built before 15 December. Written with the help of
Claude. MIT license.
