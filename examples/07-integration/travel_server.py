"""复用 7.2 的天气服务，增加固定路线的模拟车次查询。"""

from stdio_rpc import serve
from weather_server import dispatch as weather

TRAIN = {"name": "get_train", "description": "查询上海往返杭州的模拟高铁二等座班次与单程票价",
         "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}}


def dispatch(method, params):
    if method == "tools/list":
        return {"tools": [*weather(method, params)["tools"], TRAIN]}
    if method == "tools/call" and params.get("name") == TRAIN["name"]:
        if params.get("arguments"):
            raise ValueError("固定线路无需参数")
        return {"content": [{"type": "text", "text": "上海到杭州 08:00，杭州到上海 18:00，二等座单程 100 元"}]}
    return weather(method, params)


if __name__ == "__main__":
    serve(dispatch)
