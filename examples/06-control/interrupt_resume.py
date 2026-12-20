"""查看中断时的检查点和恢复时重跑的节点。"""

from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class State(TypedDict, total=False):
    city: str
    order: str
    approved: bool


def prepare(state: State):
    print("[prepare] 生成草稿")
    return {"order": f"{state['city']}酒店 2 晚"}


def review(state: State):
    print("[review] 进入节点")
    approved = interrupt({"question": "确认预订吗？", "order": state["order"]})
    print("[review] interrupt 返回", approved)
    return {"approved": approved}


def finish(state: State):
    print("[finish]", "模拟预订成功" if state["approved"] else "已取消")


def main():
    builder = StateGraph(State)
    builder.add_sequence([prepare, review, finish])
    builder.add_edge(START, "prepare")
    builder.add_edge("finish", END)
    saver = InMemorySaver()
    graph = builder.compile(checkpointer=saver)
    config = {"configurable": {"thread_id": "hotel-001"}}

    result = graph.invoke({"city": "杭州"}, config)
    print("[中断请求]", result["__interrupt__"][0].value)
    snapshot = graph.get_state(config)
    print("[已保存状态]", snapshot.values)
    print("[待执行节点]", snapshot.next)
    saved = saver.get_tuple(config)
    print("[待处理写入]", [channel for _, channel, _ in saved.pending_writes])

    answer = input("批准 y / 拒绝 n：").strip().lower()
    while answer not in ("y", "n"):
        answer = input("请输入 y 或 n：").strip().lower()
    graph.invoke(Command(resume=answer == "y"), config)
    print("[待执行节点]", graph.get_state(config).next)


if __name__ == "__main__":
    main()
