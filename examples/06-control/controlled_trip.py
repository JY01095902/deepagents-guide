"""6.8 离线旅行团队：自动查询、权限校验、批量审批和模拟下单。"""

import sys
from argparse import ArgumentParser
from pathlib import Path

from deepagents import create_deep_agent
from langchain.agents.middleware import AgentMiddleware, ModelCallLimitMiddleware, ModelRetryMiddleware
from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from model_control import DemoModel
from tool_control import UserContext

sys.path.append(str(Path(__file__).resolve().parents[1] / "05-agents"))
from team_fixture import offline_models
from travel_team import PREFERENCE, ROLES, calculate

PRICES = {"book_hotel": 400, "buy_ticket": 100}


class Policy(AgentMiddleware):
    def wrap_tool_call(self, request, handler):
        call = request.tool_call
        name = call["name"]
        if name in PRICES:
            user = request.runtime.context
            if not isinstance(user, UserContext) or user.can_book is not True:
                print("[拦截]", name, "无预订权限")
                return ToolMessage(content="无预订权限", name=name,
                                   tool_call_id=call["id"], status="error")
        result = handler(request)
        if isinstance(result, ToolMessage):
            print("[工具]", name, result.text)
        return result


def review(action):
    name = action["name"]
    label = {"book_hotel": "杭州酒店一晚", "buy_ticket": "上海到杭州 16:00 单程车票一张"}
    print("[待审批]", label[name], PRICES[name], "元")
    while True:
        answer = input("批准 a / 拒绝 r：").strip().lower()
        if answer == "a":
            return {"type": "approve"}
        if answer == "r":
            return {"type": "reject", "message": "用户拒绝，请勿再次下单。"}


def main(mode):
    orders = {}

    @tool
    def book_hotel() -> str:
        """模拟预订杭州酒店一晚，400 元。"""
        orders["book_hotel"] = PRICES["book_hotel"]
        return "已模拟预订杭州酒店一晚"

    @tool
    def buy_ticket() -> str:
        """模拟购买上海到杭州 16:00 单程车票一张，100 元。"""
        orders["buy_ticket"] = PRICES["buy_ticket"]
        return "已模拟购买上海到杭州 16:00 车票"

    models = offline_models(PREFERENCE)
    children = []
    queries = []
    for role in ("weather", "attractions", "transport"):
        description, operation = ROLES[role]
        children.append(dict(name=role, description=description, model=models[role],
                             system_prompt=description, tools=[operation]))
        queries.append(dict(name="task", id=role,
                            args={"subagent_type": role, "description": description}))
    queries.append(dict(name="calculate", id="cost",
                        args={"costs": [100, 400, 200, 100, 0], "reserve_percent": 10}))
    model = DemoModel(label="主模型", failures=1, responses=[
        AIMessage(content="", tool_calls=queries),
        AIMessage(content="", tool_calls=[dict(name=n, args={}, id=n) for n in PRICES]),
        AIMessage(content="请以模拟订单记录为准。"),
    ])
    user = UserContext(can_book=mode != "guest")
    print("[身份]", "会员" if user.can_book else "访客（测试审批通过后仍无下单权限）")
    rules = {name: {"allowed_decisions": ["approve", "reject"]} for name in PRICES}
    agent = create_deep_agent(
        model=model, subagents=children, tools=[calculate, book_hotel, buy_ticket],
        context_schema=UserContext, checkpointer=InMemorySaver(),
        interrupt_on=rules,
        middleware=[
            Policy(),
            ModelRetryMiddleware(max_retries=1, retry_on=(TimeoutError,),
                                 initial_delay=0, on_failure="error"),
            ModelCallLimitMiddleware(thread_limit=1 if mode == "limit" else 3,
                                     exit_behavior="error"),
        ],
    )
    config = {"configurable": {"thread_id": "trip-001"}}
    payload = {"messages": [("user", "预算1000元，安排上海到杭州两日游，订一晚酒店和单程车票。")]}
    try:
        while True:
            result = agent.invoke(payload, config=config, context=user)
            if not result.get("__interrupt__"):
                break
            actions = result["__interrupt__"][0].value["action_requests"]
            print("[暂停] 已下单", len(orders), "笔")
            decisions = [review(action) for action in actions]
            payload = Command(resume={"decisions": decisions})
    except ModelCallLimitExceededError:
        print("[停止] 主模型调用轮次达到上限")
    print("[模拟订单]", len(orders), "笔，合计", sum(orders.values()), "元")
    travel = "16:00 乘车去杭州" if "buy_ticket" in orders else "先游上海博物馆，赴杭交通待定"
    stay = "杭州住宿已安排" if "book_hotel" in orders else "暂不安排杭州过夜"
    print(f"[行程] {travel}；{stay}")
    return orders


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", choices=["normal", "guest", "limit"], default="normal")
    main(parser.parse_args().mode)
