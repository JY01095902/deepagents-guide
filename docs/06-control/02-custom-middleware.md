# 6.2 自定义 Middleware

给旅行助手加一条规则。查天气正常执行，遇到“订酒店”直接回复，跳过模型。

## 1. 跑两次，对比日志

在项目根目录执行 [custom_middleware.py](../../examples/06-control/custom_middleware.py)。复用 [6.1 的离线模型和天气工具](../../examples/06-control/middleware_trace.py)，模型回复和工具调用请求已预设，执行图、中间件和本地工具实际运行。无需 API Key。

```bash
uv run --locked --offline python examples/06-control/custom_middleware.py
```

```text
[收到请求] query
[模型开始] query
      [模型执行]
[模型返回]
      [工具执行] 上海
[模型开始] query
      [模型执行]
[模型返回]
[最终状态] query
[回复] 模拟预报有雨，建议带伞。
```

同一条请求只分类一次。第一次模型调用提出查天气，工具返回后，第二次模型调用给出建议。

```bash
uv run --locked --offline python examples/06-control/custom_middleware.py --booking
```

```text
[收到请求] booking
[拦截] 跳过模型
[最终状态] booking
[回复] 当前仅支持查询，未提交酒店订单。
```

`--booking` 只切换输入文本。两次使用相同的模型和工具配置。第二次没有任何模型或工具执行日志，回复由中间件生成。

## 2. 对照代码看三个 Hook

### before_agent 记录请求并修改状态

```python
class TravelState(AgentState):
    request_type: NotRequired[str]


class TravelPolicy(AgentMiddleware):
    state_schema = TravelState

    def before_agent(self, state, runtime):
        text = state["messages"][-1].text
        kind = "booking" if "订酒店" in text else "query"
        print("[收到请求]", kind)
        return {"request_type": kind}
```

`NotRequired` 允许调用方只传 messages。节点返回需要更新的字段，LangGraph 合并后，下一个节点就能读到 `state["request_type"]`。运行结束也能从 `result["request_type"]` 读取。这个字段供程序使用，不会自动加入模型提示词。

### before_model 在调用前拦截

下面两个方法都写在 TravelPolicy 类里。

```python
@hook_config(can_jump_to=["end"])
def before_model(self, state, runtime):
    if state["request_type"] == "booking":
        print("[拦截] 跳过模型")
        return {
            "messages": [AIMessage(content="当前仅支持查询，未提交酒店订单。")],
            "jump_to": "end",
        }
```

- 构图时，装饰器声明这个节点可以跳到结束路径。
- 运行时，订酒店请求返回 `jump_to` 选择该路径，并向消息历史追加一条回复。
- 查询请求默认返回 None，沿原路径进入模型。工具执行后重新进入 before_model，也会再次检查。

### wrap_model_call 记录模型调用

```python
def wrap_model_call(self, request, handler):
    print("[模型开始]", request.state["request_type"])
    response = handler(request)
    print("[模型返回]")
    return response
```

`handler(request)` 调用下一层。前后各打印一行，就能看出模型调用何时开始、何时成功返回。这里仅记录类别，避免打印用户原文。

## 3. 注册并验证

```python
agent = create_deep_agent(model=model, tools=[weather], middleware=[TravelPolicy()])
```

沿用 6.1 的执行图，省略内置中间件后，两条路径如下。

```text
before_agent → before_model ── booking → 追加回复 → 结束路径
                    ↑   └──── query → model（wrap_model_call）
                    │                    ├─ 最终回答 → 结束路径
                    └────── tools ←──────┘ 请求工具
```

试着把示例中的“帮我订酒店”改成“帮我预订一家酒店”，再运行带 --booking 的命令。关键词无法连续匹配，程序会放行，离线模型仍按预设查天气。这个实验只演示路由机制。实际下单需在工具执行处校验权限，示例没有接入下单工具。

[上一节 6.1](01-middleware.md) · [第六阶段目录](README.md) · [下一节 6.3 模型调用控制](03-model-control.md)
