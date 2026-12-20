"""观察普通 task 委派时的消息和 StateBackend 虚拟文件。"""

from argparse import ArgumentParser

from deepagents import create_deep_agent
from langchain_core.messages import AIMessage, ToolMessage

from architecture import DemoModel


class Probe(DemoModel):
    def _generate(self, messages, **kwargs):
        if self.i == 0:
            print(f"[{self.name}初始对话]", [m.text for m in messages if m.type == "human"])
        return super()._generate(messages, **kwargs)


def call(name, call_id, **args):
    return AIMessage(content="", tool_calls=[dict(name=name, id=call_id, args=args)])


def main(forward):
    preference = "我喜欢人少的地方。"
    goal = "读取 /brief.md，把建议写入 /result.md，并简短回复。"
    if forward:
        goal += preference

    parent = Probe(name="主助手", responses=[
        call("write_file", "p1", file_path="/brief.md", content="上海明天大雨，优先室内。"),
        call("task", "p2", subagent_type="planner", description=goal),
        call("read_file", "p3", file_path="/result.md"),
        AIMessage(content="演示结束"),
    ])
    child = Probe(name="子助手", responses=[
        call("read_file", "c1", file_path="/brief.md"),
        call("write_file", "c2", file_path="/result.md", content="室内备选：上海博物馆，出行前核实开放时间。"),
        AIMessage(content="建议已写入 /result.md。"),
    ])
    agent = create_deep_agent(model=parent, subagents=[{
        "name": "planner", "description": "提供活动建议",
        "system_prompt": "根据任务简报撰写建议。", "model": child,
    }])
    result = agent.invoke({"messages": [("user", preference + "预算 500 元。请安排上海活动。")]})
    print("[主图工具回执]", [(m.tool_call_id, m.name) for m in result["messages"]
                            if isinstance(m, ToolMessage)])
    print("[主图文件]", sorted(result["files"]))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--forward", action="store_true", help="把人少的偏好写进任务描述")
    main(parser.parse_args().forward)
