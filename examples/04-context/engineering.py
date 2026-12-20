"""离线对比整份行程与按天筛选的模型输入。"""

from argparse import ArgumentParser
from dataclasses import dataclass

from deepagents import create_deep_agent
from langchain.agents.middleware import wrap_model_call
from langchain_core.messages import AIMessage, HumanMessage

from context import InspectModel


@dataclass(frozen=True)
class Trip:
    days: tuple[str, ...]
    target: int
    focused: bool
    rule: str = "全程同行者使用轮椅，活动地点需有无障碍通道。"


@wrap_model_call
def select_context(request, handler):
    trip = request.runtime.context
    rows = [f"第{i}天：{plan}" for i, plan in enumerate(trip.days, 1)
            if not trip.focused or i == trip.target]
    reference = HumanMessage(content="参考资料：\n" + "\n".join([trip.rule, *rows]))
    # 仅对本次模型请求生效，不把资料写入历史消息。
    return handler(request.override(messages=[reference, *request.messages]))


def main(day):
    days = ("北京，天坛", "北京，颐和园", "上海，外滩，下午三点已约朋友",
            "杭州，西湖", "杭州，返程")
    model = InspectModel(responses=[AIMessage(content="离线占位回复")])
    agent = create_deep_agent(model=model, context_schema=Trip, middleware=[select_context])
    question = f"第{day}天下雨，换成室内活动，保留已有约定。"
    for focused in (False, True):
        print("\n=== 按天筛选 ===" if focused else "=== 完整行程 ===")
        trip = Trip(days, day, focused)
        result = agent.invoke({"messages": [("user", question)]}, context=trip)
        print("保存的消息：", [m.type for m in result["messages"]])
        print("原始行程天数：", len(trip.days))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--day", type=int, choices=range(1, 6), default=3)
    main(parser.parse_args().day)
