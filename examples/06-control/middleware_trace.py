"""离线对比 LangGraph 节点和中间件实际调用顺序。"""

from argparse import ArgumentParser

from deepagents import create_deep_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool


class Trace(AgentMiddleware):
    def before_agent(self, state, runtime):
        print("before_agent")

    def before_model(self, state, runtime):
        print("  before_model", [m.type for m in state["messages"]])

    def wrap_model_call(self, request, handler):
        print("    wrap_model_call →")
        response = handler(request)
        print("    wrap_model_call ←")
        return response

    def after_model(self, state, runtime):
        print("  after_model", [c["name"] for c in state["messages"][-1].tool_calls])

    def wrap_tool_call(self, request, handler):
        print("    wrap_tool_call →", request.tool_call["name"])
        result = handler(request)
        print("    wrap_tool_call ←")
        return result

    def after_agent(self, state, runtime):
        print("after_agent")


class OfflineModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *args, **kwargs):
        print("      [模型执行]")
        return super()._generate(messages, *args, **kwargs)


@tool
def weather(city: str) -> str:
    """查询城市的模拟天气。"""
    print("      [工具执行]", city)
    return f"{city}有雨"


def main(direct):
    replies = [AIMessage(content="你好！" if direct else "模拟预报有雨，建议带伞。")]
    if not direct:
        call = dict(name="weather", args={"city": "上海"}, id="weather-1")
        replies.insert(0, AIMessage(content="", tool_calls=[call]))
    agent = create_deep_agent(model=OfflineModel(responses=replies),
                              tools=[weather], middleware=[Trace()])
    graph = agent.get_graph()
    print("自定义节点：", [name for name in graph.nodes if name.startswith("Trace.")])
    print("执行图中的边（? 表示条件边）：")
    for edge in graph.edges:
        print(edge.source, "-?->" if edge.conditional else "-->", edge.target)

    print("\n本次执行：")
    question = "你好" if direct else "明天上海要带伞吗？"
    result = agent.invoke({"messages": [("user", question)]})
    print(result["messages"][-1].text)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--direct", action="store_true", help="模型直接回答，跳过工具")
    main(parser.parse_args().direct)
