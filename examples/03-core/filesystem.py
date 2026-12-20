"""默认离线执行文件工具。--live 让方舟模型自行选择工具。"""

from argparse import ArgumentParser

from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage

from planning import live_model

PATH = "/travel/plan.md"


class DemoModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def offline_model():
    calls = [
        ("write_file", {"file_path": PATH, "content": "# 杭州行程\n上午：西湖散步"}),
        ("ls", {"path": "/travel"}),
        ("glob", {"pattern": "*.md", "path": "/travel"}),
        ("grep", {"pattern": "西湖", "path": "/travel"}),
        ("edit_file", {"file_path": PATH, "old_string": "西湖散步", "new_string": "参观博物馆"}),
        ("read_file", {"file_path": PATH}),
    ]
    responses = [
        AIMessage(content="", tool_calls=[dict(name=name, args=args, id=str(i))])
        for i, (name, args) in enumerate(calls)
    ]
    return DemoModel(responses=responses + [AIMessage(content="演示结束")])


def main(live):
    agent = create_deep_agent(model=live_model() if live else offline_model())
    question = (
        f"在 {PATH} 创建杭州行程，上午安排西湖散步。列出目录，查找 Markdown 文件，"
        "搜索西湖。因下雨，把西湖散步改为参观博物馆，最后读回文件确认。"
    )
    result = agent.invoke({"messages": [("user", question)]})
    for msg in result["messages"]:
        if isinstance(msg, ToolMessage):
            print(f"[{msg.name}] {msg.text}")
    print("[虚拟文件]", list(result.get("files", {})))
    if live:
        print("[回答]", result["messages"][-1].text)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="调用方舟模型，可能产生费用")
    main(parser.parse_args().live)
