# 1.2 工具调用

**模型提出请求，程序执行函数。** 以天气查询为例，程序先把工具名称、用途和参数说明提供给模型。

以下是单次工具调用的伪代码，假设模型已请求查询天气。

```python
model = model.bind_tools([get_weather])
reply = model.invoke(messages)
call = reply.tool_calls[0]
forecast = get_weather.invoke(call["args"])
result = ToolMessage(content=forecast, tool_call_id=call["id"])
answer = model.invoke([*messages, reply, result])
```

第二次调用时要同时传入模型的请求和工具的结果。框架通过 `tool_call_id` 将两者配对。

如果模型接着请求查询后天的天气，就需要重复这个过程。这就是下一节的执行循环。

## 工具定义如何变成参数约束

[2.5 的天气工具](../../examples/02-quickstart/custom_tools.py) 用 @tool 装饰函数。函数名提供工具名，文档字符串说明用途，类型注解用于构建参数约束。下面查看转换后的定义并单独测试函数。

```bash
PYTHONPATH=examples/02-quickstart .venv/bin/python - <<'PY'
from custom_tools import get_weather
from langchain_core.utils.function_calling import convert_to_openai_tool
spec = convert_to_openai_tool(get_weather)["function"]
print(spec["name"], spec["description"])
print(spec["parameters"]["properties"], spec["parameters"]["required"])
print(get_weather.invoke({"city": "上海"}))
PY
```

预期看到 city 类型为 string，必填列表为 ['city']。这里查看的是 OpenAI 风格的工具定义，供应商实际请求格式可能不同。

```text
工具定义   get_weather(city: string)
模型请求   {"name":"get_weather","args":{"city":"上海"},"id":"call-1"}
本地执行   上海明天的模拟预报：大雨，18°C
工具回执   ToolMessage(content=结果, tool_call_id="call-1")
```

LangChain 标准化后的 tool_calls 每一项是字典。前面的伪代码假设只有一次调用。真实请求可能没有调用，也可能同时查询多座城市，每个请求都需要对应回执。

## 为什么工具没有执行

1. 检查本轮绑定的工具名。只在 Python 中定义函数，模型无法据此知道它可用。
2. 查看 AIMessage.tool_calls。自动选择模式允许直接回答，系统指令不必出现工具名。参数解析失败时再查 invalid_tool_calls。
3. 有请求时检查参数校验、执行权限和回执。方舟服务端 web_search 需要服务端开通，本地 get_weather 由 Python 程序执行，两种工具分别排查。

---

[上一节 · 模型与消息](01-messages.md) · [章节目录](README.md) · [下一节 · 执行循环](03-agent-loop.md)
