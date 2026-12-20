"""8.4 重放一次错误的工具调用，再修改历史 State 创建修正分支。"""

from langchain_core.callbacks import BaseCallbackHandler
from langgraph.checkpoint.memory import InMemorySaver
from langsmith import tracing_context

from travel_app.agent import build_agent
from travel_app.models import offline_model
from travel_app.observability import RequestContext
from travel_app.policies import lookup


class Steps(BaseCallbackHandler):
    def __init__(self):
        self.events = []

    def on_chat_model_start(self, serialized, messages, **kwargs):
        self.events.append("model")

    def on_tool_start(self, serialized, input_str, **kwargs):
        self.events.append(serialized["name"])


def run(agent, config, label, payload=None):
    steps = Steps()
    agent.invoke(payload, config={**config, "callbacks": [steps]}, context=RequestContext())
    # 单线程教学示例，每轮完成后立即保存该分支的最终检查点。
    thread = {"configurable": {"thread_id": config["configurable"]["thread_id"]}}
    end = agent.get_state(thread)
    print(f"[{label}]", " → ".join(steps.events), end.values["messages"][-1].text)
    return end, steps.events


def demo():
    agent = build_agent(offline_model("杭州", 640), lookup, checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "hotel-debug"}}
    question = "杭州出差一晚房费 460 元，按公司制度超出多少？"
    print("[用户]", question)
    original, first = run(agent, config, "原始", {"messages": [("user", question)]})

    history = list(agent.get_state_history(config))
    for state in reversed(history):
        cid = state.config["configurable"]["checkpoint_id"]
        print(f"[历史] step={state.metadata['step']} id={cid} next={state.next}")

    before = next(s for s in history if "tools" in s.next)
    message = before.values["messages"][-1]
    call = message.tool_calls[0]
    print("[工具执行前]", call)
    replay, second = run(agent, before.config, "原样重放")

    corrected = {**call, "args": {**call["args"], "amount": 460}}
    replacement = message.model_copy(update={"tool_calls": [corrected]})
    fork = agent.update_state(before.config, {"messages": [replacement]}, as_node="model")
    print("[新分支] next =", agent.get_state(fork).next)
    fixed, third = run(agent, fork, "修正后")
    saved = agent.get_state(original.config)
    print("[回查原分支]", saved.values["messages"][-1].text)
    return saved, replay, fixed, (first, second, third)


if __name__ == "__main__":
    with tracing_context(enabled=False):
        demo()
