"""离线演示模型路由、超时重试和备用模型。"""

from argparse import ArgumentParser

from deepagents import create_deep_agent
from langchain.agents.middleware import (
    AgentMiddleware,
    ModelFallbackMiddleware,
    ModelRetryMiddleware,
)
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage


class DemoModel(FakeMessagesListChatModel):
    label: str
    failures: int = 0
    attempts: int = 0

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, **kwargs):
        self.attempts += 1
        failed = self.attempts <= self.failures
        print(f"[{self.label}] 第 {self.attempts} 次", "超时" if failed else "成功")
        if failed:
            raise TimeoutError("模拟模型超时")
        return super()._generate(messages, **kwargs)


class TravelRouter(AgentMiddleware):
    def __init__(self, planner):
        self.planner = planner

    def wrap_model_call(self, request, handler):
        question = next(m.text for m in reversed(request.messages) if isinstance(m, HumanMessage))
        if "规划" in question:
            request = request.override(model=self.planner)
        return handler(request)


def main(mode):
    fast = DemoModel(label="快速模型", responses=[AIMessage(content="杭州在浙江省。")])
    planner = DemoModel(
        label="规划模型",
        failures={"retry": 1, "fallback": 3}.get(mode, 0),
        responses=[AIMessage(content="第一天游西湖，第二天参观杭州博物馆。")],
    )
    backup = DemoModel(label="备用模型", responses=[AIMessage(content="简版行程：西湖、杭州博物馆各一天。")])
    agent = create_deep_agent(
        model=fast,
        middleware=[
            TravelRouter(planner),
            ModelFallbackMiddleware(backup, fallback_on=(TimeoutError,)),
            ModelRetryMiddleware(
                max_retries=2, retry_on=(TimeoutError,),
                on_failure="error", initial_delay=0,
            ),
        ],
    )
    question = "杭州在哪个省？" if mode == "simple" else "请规划杭州两日游。"
    print("[用户]", question)
    result = agent.invoke({"messages": [("user", question)]})
    print("[回复]", result["messages"][-1].text)
    return fast.attempts, planner.attempts, backup.attempts


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["simple", "switch", "retry", "fallback"])
    main(parser.parse_args().mode)
