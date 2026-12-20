"""用项目已有依赖展示函数到 MCP 工具的映射，仅用于本地教学。"""

from pydantic import TypeAdapter, ValidationError

from budget import calculate_budget
from stdio_rpc import serve

schema = TypeAdapter(calculate_budget).json_schema()
tool = {"name": calculate_budget.__name__, "description": calculate_budget.__doc__,
        "inputSchema": schema}


def dispatch(method, params):
    if method == "initialize":
        return {"protocolVersion": "2025-11-25", "capabilities": {"tools": {}},
                "serverInfo": {"name": "travel-budget", "version": "1.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [tool]}
    if method != "tools/call":
        raise KeyError(method)
    if params.get("name") != tool["name"]:
        raise ValueError("未知工具")
    args = params.get("arguments", {})
    try:
        if not isinstance(args, dict) or set(args) != {"costs", "budget"}:
            raise ValueError("请提供 costs 和 budget")
        costs = TypeAdapter(list[int]).validate_python(args["costs"], strict=True)
        budget = TypeAdapter(int).validate_python(args["budget"], strict=True)
        text = calculate_budget(costs, budget)
    except (ValidationError, ValueError) as exc:
        return {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
    return {"content": [{"type": "text", "text": text}]}


if __name__ == "__main__":
    serve(dispatch)
