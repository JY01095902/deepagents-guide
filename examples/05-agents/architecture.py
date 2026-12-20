"""用预设模型请求对比真实的工具调用和子任务委派。"""

from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

QUESTION = "明天上海适合户外散步吗？"
ANSWER = "按模拟预报，建议改为室内活动。"


@tool
def get_weather(city: str) -> str:
    """查询明天的模拟天气。"""
    return f"{city}：大雨，18°C，降雨概率 90%（模拟）"


class DemoModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, **kwargs):
        last = messages[-1]
        if isinstance(last, ToolMessage):
            print(f"[{self.name}] 收到 {last.name} 结果：{last.text}")
        else:
            print(f"[{self.name}] 收到任务：{last.text}")
        return super()._generate(messages, **kwargs)


def scripted(role, tool_name, args, answer):
    call = {"name": tool_name, "args": args, "id": f"{role}-1"}
    return DemoModel(name=role, responses=[
        AIMessage(content="", tool_calls=[call]), AIMessage(content=answer)
    ])


def main():
    print("=== 单智能体 ===")
    single = create_deep_agent(
        model=scripted("主助手", "get_weather", {"city": "上海"}, ANSWER),
        tools=[get_weather],
    )
    print(single.invoke({"messages": [("user", QUESTION)]})["messages"][-1].text)

    print("\n=== 主助手 + 天气助手 ===")
    weather = {
        "name": "weather",
        "description": "评估天气对户外活动的影响",
        "system_prompt": "根据模拟预报给出简短风险判断。",
        "tools": [get_weather],
        "model": scripted("天气助手", "get_weather", {"city": "上海"}, "上海明天大雨，不宜散步。"),
    }
    task = {"subagent_type": "weather", "description": "评估上海明天的散步条件。"}
    team = create_deep_agent(model=scripted("主助手", "task", task, ANSWER), subagents=[weather])
    print(team.invoke({"messages": [("user", QUESTION)]})["messages"][-1].text)


if __name__ == "__main__":
    main()
