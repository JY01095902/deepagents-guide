"""离线演示模型。按固定场景输出工具请求，并逐段返回最终文本。"""

import re
from uuid import uuid4

from deepagents import create_deep_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from .policies import lookup
from .tools import make_hotel_tool


class TripDemoModel(BaseChatModel):
    @property
    def _llm_type(self):
        return "offline-trip"

    def bind_tools(self, tools, **kwargs):
        return self

    def reply(self, messages):
        last = messages[-1]
        if isinstance(last, ToolMessage):
            text = last.text
            if last.name == "book_hotel" and "模拟预订成功" not in text:
                text = "已拒绝，未提交订单。"
            return AIMessage(content=text)
        if last.text == "预订杭州酒店一晚":
            name, args = "book_hotel", {"city": "杭州", "nights": 1}
        elif match := re.fullmatch(r"(杭州|上海|北京)房费(\d{1,6})元", last.text):
            name, args = "check_hotel", {"city": match[1], "amount": int(match[2])}
        else:
            return AIMessage(content="请试试“杭州房费460元”或“预订杭州酒店一晚”。")
        return AIMessage(content="", tool_calls=[dict(name=name, args=args, id=uuid4().hex)])

    def _generate(self, messages, *args, **kwargs):
        return ChatResult(generations=[ChatGeneration(message=self.reply(messages))])

    def _stream(self, messages, *args, **kwargs):
        reply = self.reply(messages)
        if reply.tool_calls:
            yield ChatGenerationChunk(message=AIMessageChunk(content="", tool_calls=reply.tool_calls))
        for i in range(0, len(reply.text), 5):
            yield ChatGenerationChunk(message=AIMessageChunk(content=reply.text[i:i+5]))


def build_api_agent(*, checkpointer=None):
    @tool
    def book_hotel(city: str, nights: int) -> str:
        """模拟预订酒店，不会产生真实订单。"""
        return f"模拟预订成功：{city} {nights} 晚。"

    return create_deep_agent(
        model=TripDemoModel(), tools=[make_hotel_tool(lookup), book_hotel],
        checkpointer=InMemorySaver() if checkpointer is None else checkpointer,
        interrupt_on={"book_hotel": {"allowed_decisions": ["approve", "reject"]}},
    )
