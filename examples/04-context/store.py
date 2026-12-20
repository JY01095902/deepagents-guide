"""跨会话读取用户偏好。离线模型只用于展示输入。"""

from dataclasses import dataclass

from deepagents import create_deep_agent
from langchain.agents.middleware import wrap_model_call
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from context import InspectModel


@dataclass(frozen=True)
class User:
    user_id: str


def namespace(user):
    return ("users", user.user_id, "preferences")


@wrap_model_call
def load_preference(request, handler):
    runtime = request.runtime
    item = runtime.store.get(namespace(runtime.context), "travel")
    if item is None:
        return handler(request)
    reference = HumanMessage(content="已保存的旅行偏好：" + item.value["text"])
    return handler(request.override(messages=[reference, *request.messages]))


def main():
    store = InMemoryStore()
    agent = create_deep_agent(
        model=InspectModel(responses=[AIMessage(content="离线占位回复") for _ in range(3)]),
        context_schema=User,
        store=store,
        checkpointer=InMemorySaver(),
        middleware=[load_preference],
    )

    def ask(user, thread, text):
        print(f"\n用户 {user.user_id} / 会话 {thread}")
        config = {"configurable": {"thread_id": f"{user.user_id}:{thread}"}}
        result = agent.invoke({"messages": [("user", text)]}, config=config, context=user)
        print("会话中的用户消息：", [m.text for m in result["messages"] if m.type == "human"])

    alice, bob = User("1001"), User("1002")
    preference = "喜欢自然风景，希望避开人群。"
    ask(alice, "A", "我想去杭州。" + preference)
    # 应用只保存已明确的偏好，不保存目的地或整段对话。
    store.put(namespace(alice), "travel", {"text": preference})

    question = "帮我安排北京三日游。"
    ask(alice, "B", question)
    ask(bob, "B", question)


if __name__ == "__main__":
    main()
