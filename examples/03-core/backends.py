"""用相同的文件工具对比图状态和本地磁盘，不调用模型服务。"""

from argparse import ArgumentParser
from pathlib import Path

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend, StateBackend
from langchain_core.messages import AIMessage, ToolMessage

from filesystem import PATH, DemoModel

ROOT = Path(__file__).resolve().parents[2] / "workspace" / "03-backends"


def main(storage: str, action: str):
    calls = []
    if storage == "disk":
        target = ROOT / PATH.lstrip("/")
        print("[磁盘路径]", target)
        if action == "write" and target.exists():
            print("文件已存在，保留原内容并直接读回。")
            action = "read"
        ROOT.mkdir(parents=True, exist_ok=True)
        backend = FilesystemBackend(root_dir=ROOT, virtual_mode=True)
    else:
        backend = StateBackend()

    if action == "write":
        calls.append(("write_file", {"file_path": PATH, "content": "# 杭州行程\n上午：参观博物馆\n"}))
    calls.append(("read_file", {"file_path": PATH}))
    responses = [
        AIMessage(content="", tool_calls=[dict(name=name, args=args, id=str(i))])
        for i, (name, args) in enumerate(calls)
    ]
    model = DemoModel(responses=responses + [AIMessage(content="结束")])
    agent = create_deep_agent(model=model, backend=backend)
    result = agent.invoke({"messages": [("user", f"{action} {PATH}")]})
    for msg in result["messages"]:
        if isinstance(msg, ToolMessage):
            print(f"[{msg.name}] {msg.text}")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("storage", choices=["state", "disk"])
    parser.add_argument("action", choices=["write", "read"])
    args = parser.parse_args()
    main(args.storage, args.action)
