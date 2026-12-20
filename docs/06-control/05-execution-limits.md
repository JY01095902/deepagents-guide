# 6.5 执行限制

用同一条问题“上海和杭州要带伞吗？”观察三种停止位置。

## 1. 运行对照实验

在项目根目录运行 [execution_limits.py](../../examples/06-control/execution_limits.py)。离线模型预设回复和用量，天气工具模拟网络等待。执行图、中间件和取消操作实际运行。无需 API Key。

```bash
uv run --locked --offline python examples/06-control/execution_limits.py normal
uv run --locked --offline python examples/06-control/execution_limits.py calls
uv run --locked --offline python examples/06-control/execution_limits.py tokens
uv run --locked --offline python examples/06-control/execution_limits.py time
```

| 模式 | 模型执行次数 | 完成查询 | 最后看到 |
| --- | --- | --- | --- |
| normal | 3 | 上海、杭州 | 两地都有雨，建议带伞。 |
| calls | 2 | 上海、杭州 | 阻止第 3 次模型调用 |
| tokens | 2 | 上海 | 120/100，跳过杭州查询 |
| time | 1 | 无 | 取消上海查询 |

```text
模型 1 提出查上海（60 Token）
  ↓
上海工具执行中               ← time 在此取消
  ↓
模型 2 提出查杭州（60 Token） ← tokens 在此停止
  ↓
杭州工具完成
  ↓                          ← calls 在此停止
模型 3 汇总答案（80 Token）
```

## 2. 限制模型调用次数

把内置中间件传给 create_deep_agent 的 middleware 参数。

```python
middleware=[ModelCallLimitMiddleware(run_limit=2, exit_behavior="error")]
```

每次运行允许 2 次模型调用。before_model 在第 3 次调用前抛出 ModelCallLimitExceededError，示例在外层捕获并打印停止原因。第 2 次模型提出的工具请求仍可执行。把 run_limit 调到 3，再跑 calls 即可看到最终回答。

这里统计主图模型轮次。6.3 中同一轮内部发生的重试可能产生多次 API 请求。跨轮对话需要累计时，可配合 checkpointer、相同 thread_id 和 thread_limit。

## 3. 累计 Token 预算

示例中的 TokenBudget 用 state_schema 声明 used_tokens，在 before_agent 中归零。每次模型返回后执行以下逻辑。

```python
def after_model(self, state, runtime):
    usage = state["messages"][-1].usage_metadata
    if not usage or "total_tokens" not in usage:
        raise BudgetExceeded("缺少用量数据，停止执行")
    used = state["used_tokens"] + usage["total_tokens"]
    print(f"[Token] {used}/{self.limit}")
    if used >= self.limit:
        raise BudgetExceeded("已达到 Token 预算")
    return {"used_tokens": used}
```

运行 tokens 时，第一次累计 60，第二次累计 120，超过预算 100。异常发生在工具执行前。此示例达到预算即停止，即使刚好收到最终回答也会中止。

这是事后检查。要减少超支，应在请求前估算输入并限制本次最大输出。示例只累计主图模型返回的用量，未覆盖子智能体、额外重试或其他内部调用。接入方舟时先确认实际响应包含 usage_metadata。

## 4. 限制整次运行时间

在异步函数里包住整个 ainvoke。下面是 time 模式的简化代码。

```python
deadline = asyncio.timeout(1)
try:
    async with deadline:
        result = await agent.ainvoke({"messages": [("user", "上海和杭州要带伞吗？")]})
except TimeoutError:
    if not deadline.expired():
        raise
    print("本次运行超过 1 秒")
```

time 将天气查询延长到 3 秒。第 1 秒触发取消，工具在 await asyncio.sleep 处收到 CancelledError，打印取消日志并重新抛出。计时从进入 async with 开始，不含创建 Agent。

异步取消需要任务配合。已发出的远端请求或后台线程可能继续运行，已经提交的订单也不会自动撤销。

## 5. 同时启用

在示例中将 middleware=policies[mode] 替换为下面的参数，并把 deadline 改成 asyncio.timeout(5)。运行 normal，三轮合计 200 Token，可完整返回。将预算改成 100 再运行，观察提前停止。

```python
middleware=[
    ModelCallLimitMiddleware(run_limit=3, exit_behavior="error"),
    TokenBudget(250),
],
```

[上一节 6.4](04-tool-control.md) · [第六阶段目录](README.md) · [下一节 6.6 人工审批](06-human-in-the-loop.md)
