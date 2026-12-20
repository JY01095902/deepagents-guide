"""离线对照，模拟 MCP 方法与参数，无真实连接或协议握手。"""

from langchain_core.tools import tool


@tool
def get_weather(city: str) -> str:
    """查询模拟天气。"""
    return f"{city}有雨"


def mock_server(method, params):
    print("[模拟 MCP]", method, params)
    if method == "tools/list":
        return {"tools": [{"name": get_weather.name, "description": get_weather.description,
                           "inputSchema": get_weather.get_input_schema().model_json_schema()}]}
    if method == "tools/call" and params["name"] == get_weather.name:
        result = get_weather.invoke(params["arguments"])
        return {"content": [{"type": "text", "text": result}]}
    raise ValueError("未知方法或工具")


def main():
    tools = mock_server("tools/list", {})
    print("[发现工具]", [item["name"] for item in tools["tools"]])
    # 复用同一个预设模型请求，便于对比两条执行路径。
    call = {"name": "get_weather", "args": {"city": "杭州"}}
    print("[预设 Tool Calling]", call)
    local = get_weather.invoke(call["args"])
    print("[直接执行]", local)
    response = mock_server("tools/call", {"name": call["name"], "arguments": call["args"]})
    adapted = response["content"][0]["text"]
    print("[模拟 MCP 执行]", adapted)
    assert local == adapted


if __name__ == "__main__":
    main()
