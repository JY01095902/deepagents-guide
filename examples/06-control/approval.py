"""在终端审批一笔模拟酒店预订。"""

from deepagents import create_deep_agent
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from middleware_trace import OfflineModel


def review(action):
    print("[待审批]", action["name"], action["args"])
    while True:
        choice = input("批准 a / 修改晚数 e / 拒绝 r：").strip().lower()
        if choice == "a":
            return {"type": "approve"}
        if choice == "r":
            return {"type": "reject", "message": "用户拒绝预订，请停止下单。"}
        if choice == "e":
            nights = input("修改并批准，输入晚数（1–7）：").strip()
            if nights in list("1234567"):
                args = {**action["args"], "nights": int(nights)}
                return {"type": "edit", "edited_action": {"name": action["name"], "args": args}}
        print("输入无效，请重新选择。")


def main():
    bookings = []

    @tool
    def book_hotel(city: str, nights: int) -> str:
        """模拟预订酒店。"""
        bookings.append((city, nights))
        print(f"[模拟预订] {city} {nights} 晚")
        return "模拟预订成功"

    call = dict(name="book_hotel", args={"city": "杭州", "nights": 2}, id="order-1")
    model = OfflineModel(responses=[
        AIMessage(content="", tool_calls=[call]),
        AIMessage(content="审批流程结束。"),
    ])
    agent = create_deep_agent(
        model=model, tools=[book_hotel], checkpointer=InMemorySaver(),
        interrupt_on={"book_hotel": {"allowed_decisions": ["approve", "edit", "reject"]}},
    )
    config = {"configurable": {"thread_id": "hotel-001"}}
    result = agent.invoke({"messages": [("user", "帮我在杭州订两晚酒店。")]}, config=config)
    while result.get("__interrupt__"):
        print("[暂停] 工具执行次数", len(bookings))
        actions = result["__interrupt__"][0].value["action_requests"]
        decisions = [review(action) for action in actions]
        result = agent.invoke(Command(resume={"decisions": decisions}), config=config)
    print("[结束] 工具执行次数", len(bookings))
    return bookings


if __name__ == "__main__":
    main()
