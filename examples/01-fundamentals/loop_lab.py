"""无需密钥。固定模型选择，实际运行 LangChain、LangGraph 和本地工具。"""
import argparse

from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph.message import add_messages


@tool
def get_weather(city: str) -> str:
    """查询指定城市明天的模拟天气。"""
    return {"上海": "大雨", "北京": "晴"}.get(city, "暂无数据")


class ScriptedModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        # 预设的 AIMessage 已包含请求，无需发送工具定义给外部模型。
        return self


def build(mode):
    cities = {"direct": [], "one": ["上海"], "two": ["上海", "北京"]}[mode]
    replies = []
    if cities:
        calls = [dict(name="get_weather", args={"city": c}, id=f"call-{i}")
                 for i, c in enumerate(cities, 1)]
        replies.append(AIMessage(id="m2", content="", tool_calls=calls))
    replies.append(AIMessage(content={"direct": "你好！", "one": "上海有大雨，建议带伞。",
                                      "two": "上海有大雨，北京晴。"}[mode]))
    return create_agent(ScriptedModel(responses=replies), tools=[get_weather],
                        system_prompt="你是出行助手。", checkpointer=InMemorySaver())


def main(mode):
    graph = build(mode)
    print("工具参数", get_weather.args)
    print("图类型", type(graph).__name__)
    for edge in graph.get_graph().edges:
        print("边", edge.source, "→", edge.target)
    question = {"direct": "你好", "one": "明天去上海带伞吗？", "two": "比较上海和北京明天的天气"}[mode]
    config = {"configurable": {"thread_id": "lab"}}
    data = {"messages": [HumanMessage(id="m1", content=question)]}
    for kind, event in graph.stream(data, config, stream_mode=["updates", "values"]):
        if kind == "updates":
            print("更新", list(event))
        else:
            print("状态", [m.type for m in event["messages"]])
    snapshot = graph.get_state(config)
    messages = snapshot.values["messages"]
    for msg in messages:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            print("请求", msg.tool_calls)
        elif isinstance(msg, ToolMessage):
            print("回执", msg.tool_call_id, msg.text)
        else:
            print(msg.type, msg.text)
    for state in reversed(list(graph.get_state_history(config))):
        print("检查点", state.metadata["step"], "下一步", state.next)
    changed = add_messages(messages, [HumanMessage(id="m1", content="改写原问题")])
    added = add_messages(messages, [HumanMessage(id="new", content="继续追问")])
    print("消息数 原始/同 ID/新 ID", len(messages), len(changed), len(added))
    assert changed[0].text == "改写原问题" and len(changed) == len(messages)
    assert len(added) == len(messages) + 1 and not snapshot.next


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["direct", "one", "two"], default="one", nargs="?")
    main(parser.parse_args().mode)
