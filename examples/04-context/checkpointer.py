"""离线对照实验：观察第二轮模型输入以及各线程保存的消息。"""

from deepagents import create_deep_agent
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from context import InspectModel

PREFERENCE = "我喜欢自然风景，想避开人群。"
QUESTION = "我刚才说过什么旅行偏好？"


def ask(agent, thread, text):
    config = {"configurable": {"thread_id": thread}}
    print(f"\n[会话 {thread}] 只传入：{text}")
    result = agent.invoke({"messages": [("user", text)]}, config=config)
    print("本轮结束时的消息数：", len(result["messages"]))


def run(saver):
    # 固定回复不负责判断是否记住偏好，直接观察模型收到的 human 消息。
    model = InspectModel(responses=[AIMessage(content="离线占位回复") for _ in range(3)])
    agent = create_deep_agent(model=model, checkpointer=saver)
    ask(agent, "A", PREFERENCE)
    ask(agent, "A", QUESTION)
    if saver is not None:
        ask(agent, "B", QUESTION)
        for thread in ("A", "B"):
            config = {"configurable": {"thread_id": thread}}
            snapshot = agent.get_state(config)
            messages = snapshot.values["messages"]
            print(f"会话 {thread} 保存的消息：", [m.type for m in messages])


if __name__ == "__main__":
    print("=== 不配置 Checkpointer ===")
    run(None)
    print("\n=== 使用 InMemorySaver ===")
    run(InMemorySaver())
