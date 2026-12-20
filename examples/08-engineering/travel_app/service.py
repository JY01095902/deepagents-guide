from .observability import RequestContext, operation
from .tracing import trace_request


def ask(agent, question: str, *, trace=None, settings=None) -> str:
    context = RequestContext()
    with operation(context, "request"):
        if not question.strip():
            raise ValueError("问题不能为空")
        with trace_request(trace, context.request_id, settings) as config:
            result = agent.invoke({"messages": [("user", question)]}, context=context, config=config)
        if trace:
            usage = [m.usage_metadata for m in result["messages"] if getattr(m, "usage_metadata", None)]
            if usage:
                print("[返回消息中的 Token]", {key: sum(u.get(key, 0) for u in usage)
                      for key in ("input_tokens", "output_tokens", "total_tokens")})
            else:
                print("[Token] 模型未返回用量")
        return result["messages"][-1].text
