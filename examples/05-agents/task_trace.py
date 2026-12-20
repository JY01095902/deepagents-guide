"""离线观察 task 工具描述、角色分发与调用回执。"""

from argparse import ArgumentParser

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.utils.function_calling import convert_to_openai_tool

from architecture import DemoModel
from subagents_demo import build_team, offline_models


class TraceModel(DemoModel):
    def bind_tools(self, tools, **kwargs):
        if self.i == 0:
            for tool in tools:
                spec = convert_to_openai_tool(tool)["function"]
                if spec["name"] == "task":
                    print("[task 参数]", list(spec["parameters"]["properties"]))
                    for line in spec["description"].splitlines():
                        if "weather" in line or "attractions" in line:
                            print("[角色说明]", line)
        return self


def main(role):
    request = AIMessage(content="", tool_calls=[{
        "name": "task", "id": "call-01",
        "args": {"subagent_type": role, "description": "评估上海明天的散步条件。"},
    }])
    model = TraceModel(name="主助手", responses=[request, AIMessage(content="演示结束")])
    _, weather, attractions = offline_models()
    agent = build_team(model, weather, attractions)
    result = agent.invoke({"messages": [("user", "上海明天适合散步吗？")]})
    for msg in result["messages"]:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            print("[主图请求]", msg.tool_calls)
        elif isinstance(msg, ToolMessage):
            print("[主图回执]", msg.tool_call_id, msg.text)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--unknown", action="store_true", help="故意传入未注册的角色名")
    main("unknown" if parser.parse_args().unknown else "weather")
