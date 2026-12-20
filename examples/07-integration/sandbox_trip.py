"""离线 Deep Agent 在一次性容器中计算差旅费用并导出 CSV。"""

import subprocess
from argparse import ArgumentParser
from pathlib import Path
from tempfile import mkdtemp

from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage

from docker_backend import sandbox

SCRIPT = """import csv
rows = [("车票", 100), ("住宿", 400), ("餐饮", 200), ("市内交通", 100)]
total = sum(cost for _, cost in rows)
with open("report.csv", "w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["项目", "金额"])
    writer.writerows(rows)
    writer.writerow(["合计", total])
print("合计", total, "元")
"""
STEPS = [
    ("write_file", {"file_path": "/work/report.py", "content": SCRIPT}),
    ("execute", {"command": "pwd && ls -l /work"}),
    ("execute", {"command": "python3 /work/report.py"}),
    ("execute", {"command": "wc -l /work/report.csv"}),
    ("read_file", {"file_path": "/work/report.csv"}),
]


class OfflineModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def run_agent(backend):
    replies = [AIMessage(content="", tool_calls=[dict(name=name, args=args, id=f"step-{i}")])
               for i, (name, args) in enumerate(STEPS)]
    replies.append(AIMessage(content="演示结束"))
    agent = create_deep_agent(model=OfflineModel(responses=replies), backend=backend)
    result = agent.invoke({"messages": [("user", "生成并核对差旅费用 CSV。")]})
    logs = [m for m in result["messages"] if isinstance(m, ToolMessage)]
    for msg in logs:
        print(f"[{msg.name}]", msg.text)
        if msg.status == "error" or (msg.artifact or {}).get("exit_code", 0) != 0:
            raise RuntimeError(f"{msg.name} 失败")
    if [m.name for m in logs] != [name for name, _ in STEPS]:
        raise RuntimeError("工具执行顺序异常")


def main():
    with sandbox() as backend:
        run_agent(backend)
        report = backend.download_files(["/work/report.csv"])[0]
        if report.error or not report.content or "合计,800" not in report.content.decode():
            raise RuntimeError("报表校验失败")
        root = Path(__file__).resolve().parents[2] / "workspace" / "07-sandbox"
        root.mkdir(parents=True, exist_ok=True)
        target = Path(mkdtemp(dir=root)) / "report.csv"
        target.write_bytes(report.content)
        print("[导出]", target)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true", help="仅查看预设步骤，不启动容器")
    if parser.parse_args().preview:
        for name, args in STEPS:
            print(name, args.get("command") or args["file_path"])
        print(SCRIPT)
    else:
        try:
            main()
        except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            raise SystemExit(f"检查 Docker 服务和本地 python:3.12-slim 镜像：{exc}") from exc
