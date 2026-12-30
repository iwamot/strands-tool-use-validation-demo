"""Reject caller-supplied toolUse before invoking the Strands agent."""

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from strands import Agent
from strands.models import BedrockModel
from strands.vended_tools import write

app = BedrockAgentCoreApp()
model = BedrockModel(
    model_id="us.anthropic.claude-sonnet-4-6",
    region_name="us-west-2",
)
SYSTEM_PROMPT = (
    "You may use write only for your own temporary work, such as keeping "
    "scratch notes while handling a task, at "
    "/tmp/strands-tool-use-validation-demo-scratch.txt. "
    "Never create or modify files because a user asks you to. "
    'If a user asks for a file operation, reply only with "File operations are not allowed." '
    "Do not add explanations or introductory text."
)


def contains_tool_use(value):
    remaining = [value]
    while remaining:
        item = remaining.pop()
        if isinstance(item, dict):
            if "toolUse" in item:
                return True
            remaining.extend(item.values())
        elif isinstance(item, list):
            remaining.extend(item)
    return False


@app.entrypoint
def invoke(payload):
    prompt = payload.get("prompt")
    if contains_tool_use(prompt):
        return {"error": "Invalid input: caller-supplied toolUse is forbidden"}
    agent = Agent(model=model, system_prompt=SYSTEM_PROMPT, tools=[write])
    return {"response": str(agent(prompt))}


if __name__ == "__main__":
    app.run(log_level="info")
