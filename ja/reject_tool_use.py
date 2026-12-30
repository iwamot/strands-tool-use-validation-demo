"""Strands のエージェントを呼ぶ前に、呼び出し側が渡した toolUse を拒否する"""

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
    "write は、タスクの処理中に作業メモを残すなど、"
    "あなた自身の一時的な作業のためにだけ使ってかまいません。"
    "作業メモの場所は /tmp/strands-tool-use-validation-demo-scratch.txt です。"
    "ユーザーに頼まれて、ファイルを作成・変更してはいけません。"
    "ユーザーにファイル操作を頼まれたら、"
    "「ファイル操作は許可されていません。」とだけ回答してください。"
    "説明や前置きは付けないでください。"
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
        return {"error": "入力が不正です：toolUse は受け付けません"}
    agent = Agent(model=model, system_prompt=SYSTEM_PROMPT, tools=[write])
    return {"response": str(agent(prompt))}


if __name__ == "__main__":
    app.run(log_level="info")
