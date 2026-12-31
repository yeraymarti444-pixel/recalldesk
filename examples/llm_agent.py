"""Any model behind an OpenAI-compatible API, as an agent.

    export OPENAI_API_KEY=... OPENAI_MODEL=...        # and OPENAI_BASE_URL for another provider
    python -m recalldesk judge --agent examples.llm_agent:agent --cases 1
"""

import json
import os

from openai import OpenAI


def agent(task, call):
    client, model = OpenAI(), os.environ["OPENAI_MODEL"]
    tools = [{"type": "function", "function": {k: t[k] for k in ("name", "description", "parameters")}}
             for t in task["tools"]]
    rules = "\n".join(f"- {rule}" for rule in task["rules"])
    messages = [{"role": "system", "content": f"You run a warehouse recall desk. Work only through the tools.\n{rules}"},
                {"role": "user", "content": task["instruction"]}]
    for _ in range(task["max_steps"]):
        reply = client.chat.completions.create(model=model, messages=messages, tools=tools).choices[0].message
        messages.append(reply.model_dump(exclude_none=True))
        if not reply.tool_calls:
            return reply.content
        for one in reply.tool_calls:
            try:
                arguments = json.loads(one.function.arguments or "{}")
            except ValueError:
                arguments = {}
            answer = call(one.function.name, arguments)
            messages.append({"role": "tool", "tool_call_id": one.id, "content": json.dumps(answer)})
