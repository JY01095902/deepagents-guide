"""对同一条旅行任务分别应用三种执行限制。"""

import asyncio
from argparse import ArgumentParser

from deepagents import create_deep_agent
from langchain.agents.middleware import AgentMiddleware, AgentState, ModelCallLimitMiddleware
from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from typing_extensions import NotRequired

from middleware_trace import OfflineModel


class BudgetExceeded(Exception):
    pass


class BudgetState(AgentState):
    used_tokens: NotRequired[int]


class TokenBudget(AgentMiddleware):
    state_schema = BudgetState

    def __init__(self, limit):
        self.limit = limit

    def before_agent(self, state, runtime):
        return {"used_tokens": 0}

    def after_model(self, state, runtime):
        usage = state["messages"][-1].usage_metadata
        if not usage or "total_tokens" not in usage:
            raise BudgetExceeded("缺少用量数据，停止执行")
        used = state["used_tokens"] + usage["total_tokens"]
        print(f"[Token] {used}/{self.limit}")
        if used >= self.limit:
            raise BudgetExceeded("已达到 Token 预算")
        return {"used_tokens": used}


async def main(mode):
    @tool
    async def weather(city: str) -> str:
        """查询模拟天气。"""
        print("[开始查询]", city)
        try:
            await asyncio.sleep(3 if mode == "time" else 0)
        except asyncio.CancelledError:
            print("[取消查询]", city)
            raise
        print("[完成查询]", city)
        return f"{city}有雨"

    replies = []
    for city in ["上海", "杭州"]:
        replies.append(AIMessage(
            content="",
            tool_calls=[dict(name="weather", args={"city": city}, id=f"call-{len(replies)}")],
            usage_metadata=dict(input_tokens=40, output_tokens=20, total_tokens=60),
        ))
    replies.append(AIMessage(
        content="两地都有雨，建议带伞。",
        usage_metadata=dict(input_tokens=60, output_tokens=20, total_tokens=80),
    ))
    policies = {
        "normal": [],
        "calls": [ModelCallLimitMiddleware(run_limit=2, exit_behavior="error")],
        "tokens": [TokenBudget(100)],
        "time": [],
    }
    agent = create_deep_agent(model=OfflineModel(responses=replies),
                              tools=[weather], middleware=policies[mode])
    deadline = asyncio.timeout(1 if mode == "time" else None)
    try:
        async with deadline:
            result = await agent.ainvoke({"messages": [("user", "上海和杭州要带伞吗？")]})
        print("[回复]", result["messages"][-1].text)
    except ModelCallLimitExceededError:
        print("[停止] 已调用模型 2 次，阻止第 3 次")
    except BudgetExceeded as exc:
        print("[停止]", exc)
    except TimeoutError:
        if not deadline.expired():
            raise
        print("[停止] 本次运行超过 1 秒")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["normal", "calls", "tokens", "time"])
    asyncio.run(main(parser.parse_args().mode))
