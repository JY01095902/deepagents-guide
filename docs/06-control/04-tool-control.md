# 6.4 工具调用控制

模型提出预订酒店后，应用先检查权限和入住晚数，再决定是否调用工具。示例规则为有权限的用户每次可订 1 至 7 晚。

## 1. 运行三种场景

在项目根目录执行 [tool_control.py](../../examples/06-control/tool_control.py)。沿用 6.1 的离线模型，预设工具请求和最终回复。中间件与本地模拟工具真实运行，无需 API Key，不产生订单。

```bash
uv run --locked --offline python examples/06-control/tool_control.py guest
uv run --locked --offline python examples/06-control/tool_control.py allow
uv run --locked --offline python examples/06-control/tool_control.py limit
```

| 模式 | 权限 | 请求 | 工具执行次数 | 工具消息 |
| --- | --- | --- | --- | --- |
| guest | 无 | 2 晚 | 0 | 没有预订权限 |
| allow | 有 | 2 晚 | 1 | 模拟预订成功，杭州 2 晚 |
| limit | 有 | 10 晚 | 0 | 仅允许预订 1 至 7 晚 |

重点看 allow 的日志。城市名前后的空格在进入工具前已被去掉。

```text
[模型预设参数] {'city': ' 杭州 ', 'nights': 2}
      [模型执行]
[工具执行] city='杭州', nights=2
      [模型执行]
[工具消息] success 模拟预订成功，杭州 2 晚
[执行次数] 1
```

## 2. 在工具前设置检查

```text
模型生成 book_hotel 请求
  ↓
BookingPolicy.wrap_tool_call
  ├─ 无权限或参数不合法 → 返回错误 ToolMessage ─┐
  └─ 通过 → 清理城市名 → handler → 工具结果 ───┤
                                             ↓
                                         模型继续处理
```

### 第一步，应用传入权限

```python
agent = create_deep_agent(
    model=model, tools=[book_hotel], context_schema=UserContext,
    middleware=[BookingPolicy()],
)
result = agent.invoke(
    {"messages": [("user", "帮我在杭州订 2 晚酒店。")]},
    context=UserContext(can_book=False),
)
```

示例用命令行模式模拟身份。实际应用由服务端根据登录身份确定权限。模型只提供 city 和 nights。缺失权限时拒绝预订。

### 第二步，拦截无权限或超限的请求

以下是 wrap_tool_call 的关键逻辑。其他工具通过 handler(request) 原样放行。

```python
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
```

直接返回 ToolMessage 就跳过了 handler。保留原始 tool_call_id，模型才能将拒绝原因与对应的调用配对。超限时直接拒绝，避免擅自把用户要求的 10 晚改成 7 晚。

### 第三步，修改参数并放行

```python
city = args.get("city")
if not isinstance(city, str) or not city.strip():
    return deny("城市不能为空")
updated = {**args, "city": city.strip()}
return handler(request.override(tool_call={**call, "args": updated}))
```

复制原调用并替换 args，保留工具名称和调用 ID。原始消息仍记录模型提出的参数，工具收到清理后的值。

## 3. 为什么拦截后仍有两次模型执行？

6.2 用 jump_to 结束请求。这里仅拒绝一次工具调用。第一次模型提出请求，第二次模型收到错误消息后可以解释原因或调整方案。示例打印的是 ToolMessage，最终模型回复已预设。执行次数由工具函数内部记录，可直接验证工具有没有运行。

试着把示例中的 10 改成 7，再运行 limit，观察执行次数从 0 变成 1。

[上一节 6.3](03-model-control.md) · [第六阶段目录](README.md) · [下一节 6.5 执行限制](05-execution-limits.md)
