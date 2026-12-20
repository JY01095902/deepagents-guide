"""离线对比两种摘要阈值，打印主模型实际收到的消息。"""

from deepagents import create_deep_agent
from deepagents.backends import StateBackend
from deepagents.middleware import SummarizationMiddleware
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from context import InspectModel

HISTORY = [
    ("user", "我想去杭州，同行者使用轮椅，行程必须无障碍。"),
    ("assistant", "好的，计划玩几天？"),
    ("user", "三天，喜欢自然风景。"),
    ("assistant", "明白，优先考虑自然风景。"),
    ("user", "第一天想去西湖。"),
    ("assistant", "好的，第一天安排西湖。"),
    ("user", "第二天如果下雨呢？"),
]


def run(threshold):
    print(f"\n=== 触发阈值：{threshold} 条 ===")
    backend = StateBackend()
    summary_model = FakeMessagesListChatModel(responses=[
        AIMessage(content="杭州三日游，同行者使用轮椅，必须无障碍，喜欢自然风景。")
    ])
    agent = create_deep_agent(
        model=InspectModel(responses=[AIMessage(content="离线占位回复")]),
        backend=backend,
        middleware=[SummarizationMiddleware(
            model=summary_model, backend=backend,
            trigger=("messages", threshold), keep=("messages", 3),
        )],
    )
    result = agent.invoke({"messages": HISTORY})
    print("最终状态消息数（含本次回复）：", len(result["messages"]))
    print("原始首条消息：", result["messages"][0].text)
    print("虚拟文件：", list(result.get("files", {})))


if __name__ == "__main__":
    run(20)
    run(6)
