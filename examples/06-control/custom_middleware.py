"""用离线旅行助手观察日志、状态更新和请求拦截。"""

from argparse import ArgumentParser

from deepagents import create_deep_agent
from langchain.agents.middleware import AgentMiddleware, AgentState, hook_config
from langchain_core.messages import AIMessage
from typing_extensions import NotRequired

from middleware_trace import OfflineModel, weather


class TravelState(AgentState):
    request_type: NotRequired[str]


class TravelPolicy(AgentMiddleware):
    state_schema = TravelState

    def before_agent(self, state, runtime):
        text = state["messages"][-1].text
        kind = "booking" if "订酒店" in text else "query"
        print("[收到请求]", kind)
        return {"request_type": kind}

    @hook_config(can_jump_to=["end"])
    def before_model(self, state, runtime):
        if state["request_type"] == "booking":
            print("[拦截] 跳过模型")
            return {
                "messages": [AIMessage(content="当前仅支持查询，未提交酒店订单。")],
                "jump_to": "end",
            }

    def wrap_model_call(self, request, handler):
        print("[模型开始]", request.state["request_type"])
        response = handler(request)
        print("[模型返回]")
        return response


def main(booking):
    question = "帮我订酒店" if booking else "上海明天要带伞吗？"
    model = OfflineModel(responses=[
        AIMessage(content="", tool_calls=[
            {"name": "weather", "args": {"city": "上海"}, "id": "weather-1"}
        ]),
        AIMessage(content="模拟预报有雨，建议带伞。"),
    ])
    agent = create_deep_agent(model=model, tools=[weather], middleware=[TravelPolicy()])
    result = agent.invoke({"messages": [("user", question)]})
    print("[最终状态]", result["request_type"])
    print("[回复]", result["messages"][-1].text)
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--booking", action="store_true", help="测试订酒店请求")
    main(parser.parse_args().booking)
