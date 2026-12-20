# 8.5 Testing 自动化测试

继续用 8.4 的案例。杭州房费 460 元，示例上限 400 元。除了检查“超出 60 元”，还要确认工具收到的参数、真实执行次数和结果回传路径。

## 1. 先运行测试

在项目根目录执行。使用 Python 自带的 unittest 和现有依赖，无需安装、API Key 或真实模型。

```bash
# 只运行本节 7 个单元测试
.venv/bin/python -m unittest discover -s examples/08-engineering/tests/unit -t examples/08-engineering -v

# 只运行本节 2 个集成测试
.venv/bin/python -m unittest discover -s examples/08-engineering/tests/integration -t examples/08-engineering -v

# 运行第八阶段全部测试
.venv/bin/python -m unittest discover -s examples/08-engineering/tests -t examples/08-engineering -v
```

预期分别看到 7、2、19 个测试及 OK。遇到 FAIL 先看期望值和实际值，ERROR 先读异常类型和堆栈。

## 2. 决定哪些组件需要替换

| 测试文件 | 真实运行 | 用替身控制 |
| --- | --- | --- |
| [test_tools.py](../../examples/08-engineering/tests/unit/test_tools.py) | Tool 参数校验、金额计算 | 制度查询结果 |
| [test_middleware.py](../../examples/08-engineering/tests/unit/test_middleware.py) | LoggingMiddleware、事件记录 | handler 返回或抛出的异常 |
| [test_agent.py](../../examples/08-engineering/tests/unit/test_agent.py) | Agent 组装逻辑、空输入检查 | 创建 Agent 的工厂或 Agent 对象 |
| [test_agent_loop.py](../../examples/08-engineering/tests/integration/test_agent_loop.py) | Deep Agent 执行图、工具、制度查询和日志中间件 | 模型输出 |

## 3. 单独测 Tool

```python
lookup = Mock(return_value=HotelPolicy(400, "测试制度"))
tool = make_hotel_tool(lookup)
result = tool.invoke({"city": "杭州", "amount": 460})

lookup.assert_called_once_with("杭州")
self.assertIn("超出 60 元", result)
```

用 invoke 走真实参数校验。再覆盖两条边界。lookup 返回 None 时应提示无法核算。缺少 amount 时应在进入业务函数前抛出 ValidationError，lookup 一次也不应执行。

## 4. 单独测 Middleware

```python
reply = ToolMessage(content="超出 60 元", tool_call_id="call-1")
handler = Mock(return_value=reply)
with self.assertLogs(logger, level="INFO") as logs:
    result = self.middleware.wrap_tool_call(self.request, handler)

handler.assert_called_once_with(self.request)
self.assertIs(result, reply)
self.assertEqual([r.msg for r in logs.records], ["tool.start", "tool.end"])
```

在 setUp 中用 SimpleNamespace 提供 runtime.context 和 tool_call 即可。把 handler 换成 Mock(side_effect=TimeoutError("测试超时")) 可以稳定触发失败分支。断言日志出现 tool.error，且原异常仍传给调用者。

## 5. 单独测 Agent 组装

```python
@patch("travel_app.agent.create_deep_agent")
def test_build_registers_hotel_tool(self, create):
    model = Mock()
    build_agent(model, Mock())
    config = create.call_args.kwargs
    self.assertIs(config["model"], model)
    self.assertEqual([t.name for t in config["tools"]], ["check_hotel"])
```

patch 要替换被测模块实际查找的名称。agent.py 已经直接导入 create_deep_agent，所以这里替换 travel_app.agent.create_deep_agent。此测试只检查传给工厂的配置，下一步才验证图能运行。

## 6. 用 Mock Model 做集成测试

打开 [models.py](../../examples/08-engineering/travel_app/models.py)。DemoModel 继承 FakeMessagesListChatModel，通过 bind_tools 兼容工具绑定。offline_model("杭州", 460) 构造第一条 AIMessage，预设 check_hotel 的参数。第二轮检测到 ToolMessage 后回显工具实际结果。

```text
HumanMessage       杭州房费 460 元，超多少？
  ↓
AIMessage          预设 check_hotel(杭州, 460)，调用 ID hotel-1
  ↓
ToolMessage        真实计算 460 − 400 = 60，关联 hotel-1
  ↓
AIMessage          回显工具结果
```

集成测试使用 Mock(wraps=lookup)，它会执行真实的示例查询并统计调用。断言消息顺序、调用参数、关联 ID、工具状态、计算结果以及两轮模型和一轮工具的日志。直接回答路径则用 DemoModel(responses=[AIMessage(content="你好！")])，确认没有 ToolMessage，也没有制度查询。

## 7. 复现一次回归

在 test_agent_loop.py 的 test_tool_call_and_return 中，仅把 offline_model("杭州", 460) 改为 offline_model("杭州", 640)，保持问题和断言不变。从项目根目录运行单个用例。

```bash
(cd examples/08-engineering && ../../.venv/bin/python -m unittest tests.integration.test_agent_loop.AgentLoopTests.test_tool_call_and_return -v)
```

预期先在工具参数断言看到 640 与 460 的差异。改回 460 后再次运行。这个实验验证了测试能发现工具参数偏差。要判断真实 DeepSeek 是否能从不同表达中提取正确房费，需要 8.6 的评估集和真实模型调用。

[上一节 8.4](04-debugging.md) · [第八阶段目录](README.md) · [下一节 8.6 Evaluation](06-evaluation.md)
