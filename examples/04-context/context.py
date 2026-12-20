"""在离线模型入口观察 Deep Agents 实际传入的消息和工具。"""

from argparse import ArgumentParser

from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langchain_core.utils.function_calling import convert_to_openai_tool


@tool
def get_weather(city: str) -> str:
    """查询城市明天的模拟天气。"""
    return "上海明天有雨（模拟）" if city == "上海" else "暂无数据"


class InspectModel(FakeMessagesListChatModel):
    full: bool = False

    def bind_tools(self, tools, **kwargs):
        return self.bind(tools=[convert_to_openai_tool(t) for t in tools])

    def _generate(self, messages, **kwargs):
        print(f"\n第 {self.i + 1} 次模型调用")
        print("工具列表：", [t["function"]["name"] for t in kwargs["tools"]])
        if self.full:
            print("天气工具定义：", next(t["function"] for t in kwargs["tools"] if t["function"]["name"] == "get_weather"))
        for msg in messages:
            if msg.type == "system" and self.full:
                print("system:", msg.content)
            elif msg.type == "system":
                print("system:", msg.text[:80] + ("…" if len(msg.text) > 80 else ""))
            elif isinstance(msg, AIMessage) and msg.tool_calls:
                print("ai:", msg.tool_calls)
            else:
                print(f"{msg.type}:", msg.text)
        return super()._generate(messages, **kwargs)


def main(full):
    model = InspectModel(full=full, responses=[
        AIMessage(content="", tool_calls=[
            {"name": "get_weather", "args": {"city": "上海"}, "id": "weather-1"}
        ]),
        AIMessage(content="模拟预报说明天上海有雨，建议带伞。"),
    ])
    agent = create_deep_agent(model=model, tools=[get_weather], system_prompt="你是旅行助手。")
    result = agent.invoke({"messages": [("user", "明天去上海要带伞吗？")]})
    print("\n最终 State.messages：", [m.type for m in result["messages"]])
    print("回答：", result["messages"][-1].text)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="查看完整系统消息和天气工具定义")
    main(parser.parse_args().full)
