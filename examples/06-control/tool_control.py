"""离线模拟酒店预订，观察工具是否执行及其实际入参。"""

from argparse import ArgumentParser
from dataclasses import dataclass

from deepagents import create_deep_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

from middleware_trace import OfflineModel


@dataclass(frozen=True)
class UserContext:
    can_book: bool


class BookingPolicy(AgentMiddleware):
    def wrap_tool_call(self, request, handler):
        call = request.tool_call
        if call["name"] != "book_hotel":
            return handler(request)

        def deny(reason):
            return ToolMessage(content=reason, tool_call_id=call["id"],
                               name=call["name"], status="error")

        user = request.runtime.context
        if not isinstance(user, UserContext) or user.can_book is not True:
            return deny("没有预订权限")

        args = call["args"]
        nights = args.get("nights")
        if type(nights) is not int or not 1 <= nights <= 7:
            return deny("仅允许预订 1 至 7 晚")

        city = args.get("city")
        if not isinstance(city, str) or not city.strip():
            return deny("城市不能为空")
        updated = {**args, "city": city.strip()}
        return handler(request.override(tool_call={**call, "args": updated}))


def main(mode):
    executed = []

    @tool
    def book_hotel(city: str, nights: int) -> str:
        """模拟预订酒店。"""
        executed.append((city, nights))
        print(f"[工具执行] city={city!r}, nights={nights}")
        return f"模拟预订成功，{city} {nights} 晚"

    nights = 10 if mode == "limit" else 2
    args = {"city": " 杭州 ", "nights": nights}
    call = {"name": "book_hotel", "args": args, "id": "booking-1"}
    model = OfflineModel(responses=[
        AIMessage(content="", tool_calls=[call]),
        AIMessage(content="已收到工具结果。"),
    ])
    agent = create_deep_agent(
        model=model, tools=[book_hotel], context_schema=UserContext,
        middleware=[BookingPolicy()],
    )
    print("[模型预设参数]", args)
    result = agent.invoke(
        {"messages": [("user", f"帮我在杭州订 {nights} 晚酒店。")]},
        context=UserContext(can_book=mode != "guest"),
    )
    reply = next(m for m in result["messages"] if isinstance(m, ToolMessage))
    print("[工具消息]", reply.status, reply.content)
    print("[执行次数]", len(executed))
    return executed, reply


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["guest", "allow", "limit"])
    main(parser.parse_args().mode)
