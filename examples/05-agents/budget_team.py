"""同一道预算题：主助手自己处理或委派给专业助手。"""

from argparse import ArgumentParser
from decimal import Decimal
from pathlib import Path

from deepagents import create_deep_agent
from deepagents.backends.utils import create_file_data
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

from architecture import DemoModel

QUESTION = "一人车票 300 元，住宿 500 元，按旅行预算规范估算总额。"
SKILL = "/skills/trip-budget/SKILL.md"


@tool
def calculate(costs: list[int], reserve_percent: int) -> str:
    """按传入的整元费用和机动金百分比计算小计、机动金和总额。"""
    subtotal = sum(costs)
    reserve = Decimal(subtotal) * reserve_percent / 100
    return f"小计 {subtotal} 元，机动金 {reserve} 元，合计 {subtotal + reserve} 元"


def call(name, **args):
    return AIMessage(content="", tool_calls=[dict(name=name, args=args, id=f"call-{name}")])


def run(delegate):
    print("\n===", "委派" if delegate else "直接处理", "===")
    rules = (Path(__file__).parent / SKILL.lstrip("/")).read_text(encoding="utf-8")
    answer = "已知费用含机动金共 880 元，未计餐饮和门票。"
    worker = DemoModel(name="预算助手" if delegate else "主助手", responses=[
        call("read_file", file_path=SKILL),
        call("calculate", costs=[300, 500], reserve_percent=10),
        AIMessage(content=answer),
    ])
    capabilities = dict(model=worker, tools=[calculate], skills=["/skills/"])
    if delegate:
        parent = DemoModel(name="主助手", responses=[
            call("task", subagent_type="budget", description=QUESTION),
            AIMessage(content=answer),
        ])
        budget = dict(name="budget", description="估算旅行预算",
                      system_prompt="按预算规范核算费用并说明范围。", **capabilities)
        agent = create_deep_agent(model=parent, subagents=[budget])
    else:
        agent = create_deep_agent(**capabilities)

    result = agent.invoke({"messages": [("user", QUESTION)], "files": {SKILL: create_file_data(rules)}})
    print("[主图工具回执]", [m.name for m in result["messages"] if isinstance(m, ToolMessage)])
    print("[最终回答]", result["messages"][-1].text)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["direct", "team", "both"], default="both")
    mode = parser.parse_args().mode
    if mode != "team":
        run(False)
    if mode != "direct":
        run(True)
