"""从同一次执行中观察节点更新和消息历史。"""

from sys import argv

from langchain_core.messages import AIMessage, ToolMessage

from custom_tools import build_agent


def main(question: str) -> None:
    inputs = {"messages": [{"role": "user", "content": question}]}
    for mode, data in build_agent().stream(inputs, stream_mode=["updates", "values"]):
        if mode == "values":
            print("[状态]", " → ".join(m.type for m in data["messages"]))
            continue

        for node, update in data.items():
            if not isinstance(update, dict):
                continue
            for msg in update.get("messages", []):
                if isinstance(msg, AIMessage):
                    for call in msg.tool_calls:
                        print(f"[{node}] 请求 {call['name']} {call['args']} id={call['id']}")
                    if msg.text:
                        print(f"[{node}] {msg.text}")
                elif isinstance(msg, ToolMessage):
                    print(f"[{node}] id={msg.tool_call_id} {msg.text}")


if __name__ == "__main__":
    main(" ".join(argv[1:]) or "明天去上海需要带伞吗？")
