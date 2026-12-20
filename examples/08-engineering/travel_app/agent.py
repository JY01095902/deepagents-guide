from deepagents import create_deep_agent

from .observability import LoggingMiddleware, RequestContext
from .tools import make_hotel_tool


def build_agent(model, lookup, *, checkpointer=None):
    return create_deep_agent(
        model=model,
        checkpointer=checkpointer,
        context_schema=RequestContext,
        middleware=[LoggingMiddleware()],
        tools=[make_hotel_tool(lookup)],
        system_prompt="你是差旅助手。住宿金额结论应有制度依据，保留出处，资料不足时说明缺失信息。",
    )
