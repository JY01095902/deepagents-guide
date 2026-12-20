"""教学用 MCP stdio 服务，仅实现本节所需方法。stdout 只写协议消息。"""

from stdio_rpc import serve

VERSION = "2025-11-25"
WEATHER = {"杭州": "有雨", "上海": "晴"}
TOOL = {"name": "get_weather", "description": "查询杭州或上海的模拟天气",
        "inputSchema": {"type": "object", "properties": {"city": {"type": "string"}},
                        "required": ["city"], "additionalProperties": False}}


def dispatch(method, params):
    if method == "initialize":
        return {"protocolVersion": VERSION, "capabilities": {"tools": {}},
                "serverInfo": {"name": "travel-weather", "version": "1.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        args = params.get("arguments", {})
        if params.get("name") != TOOL["name"] or set(args) != {"city"}:
            raise ValueError("工具名或参数错误")
        city = args["city"]
        text = city + WEATHER[city] if city in WEATHER else "没有该城市的天气数据"
        return {"content": [{"type": "text", "text": text}], "isError": city not in WEATHER}
    raise KeyError(method)


if __name__ == "__main__":
    serve(dispatch)
