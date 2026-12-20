"""追踪技能扫描与模型输入。默认离线，--live 让方舟模型自主选择。"""

import os
from argparse import ArgumentParser
from pathlib import Path

from deepagents import create_deep_agent
from deepagents.backends import StateBackend
from deepagents.backends.utils import create_file_data
from dotenv import load_dotenv
from langchain_core.messages import AIMessage, ToolMessage
from langchain_openai import ChatOpenAI

from architecture import DemoModel

HERE = Path(__file__).resolve().parent
QUESTIONS = {
    "budget": "一人旅行，车票 300 元，住宿 500 元，帮我估算含机动金的预算。",
    "route": "帮我安排杭州一日游，考虑下雨的情况。",
    "chat": "你好！",
}


class TraceBackend(StateBackend):
    def download_files(self, paths):
        print("[后端批量读取]", paths)
        return super().download_files(paths)


class Probe(DemoModel):
    def _generate(self, messages, **kwargs):
        system = "\n".join(m.text for m in messages if m.type == "system")
        print("\n[系统消息中的技能目录]")
        for line in system.splitlines():
            if "trip-budget" in line or "day-plan" in line:
                print(line)
        text = "\n".join(m.text for m in messages)
        print("[上下文含正文特征句] 预算：", "预留 10% 机动金" in text,
              "行程：", "预留 30 分钟转场" in text)
        return super()._generate(messages, **kwargs)


def offline_model(case):
    replies = []
    if case != "chat":
        name = "trip-budget" if case == "budget" else "day-plan"
        args = {"file_path": f"/skills/{name}/SKILL.md"}
        replies.append(AIMessage(content="", tool_calls=[dict(name="read_file", args=args, id="r1")]))
    replies.append(AIMessage(content="离线演示结束"))
    return Probe(name="主助手", responses=replies)


def main(case, live):
    if live:
        load_dotenv(HERE.parents[1] / ".env")
        model = ChatOpenAI(model=os.environ["ARK_MODEL"], api_key=os.environ["ARK_API_KEY"],
                           base_url=os.environ["ARK_BASE_URL"], use_responses_api=True)
    else:
        model = offline_model(case)
    files = {"/" + p.relative_to(HERE).as_posix(): create_file_data(p.read_text(encoding="utf-8"))
             for p in (HERE / "skills").glob("*/SKILL.md")}
    agent = create_deep_agent(model=model, backend=TraceBackend(), skills=["/skills/"])
    result = agent.invoke({"messages": [("user", QUESTIONS[case])], "files": files})
    for msg in result["messages"]:
        if isinstance(msg, AIMessage):
            for call in msg.tool_calls:
                print("[工具请求]", call["name"], call["args"])
        elif isinstance(msg, ToolMessage):
            print("[工具回执]", msg.name, msg.status)
    print(result["messages"][-1].text)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=QUESTIONS)
    parser.add_argument("--live", action="store_true", help="调用方舟模型，可能产生费用")
    args = parser.parse_args()
    main(args.case, args.live)
