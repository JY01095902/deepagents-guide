# 6.3 模型调用控制

旅行助手先按问题选模型。选中的模型超时就重试，连续三次超时再用备用模型。

## 1. 跑四次，看谁回答

在项目根目录运行 [model_control.py](../../examples/06-control/model_control.py)。示例用三个离线模型预设回答和超时次数，实际执行 Deep Agents 中间件，无需 API Key。

```bash
uv run --locked --offline python examples/06-control/model_control.py simple
uv run --locked --offline python examples/06-control/model_control.py switch
uv run --locked --offline python examples/06-control/model_control.py retry
uv run --locked --offline python examples/06-control/model_control.py fallback
```

| 参数 | 用户输入 | 预期调用顺序 |
| --- | --- | --- |
| simple | 杭州在哪个省？ | 快速模型成功 |
| switch | 请规划杭州两日游。 | 规划模型成功 |
| retry | 同上 | 规划模型超时 → 规划模型成功 |
| fallback | 同上 | 规划模型连续超时 3 次 → 备用模型成功 |

最后一条命令输出如下。

```text
[用户] 请规划杭州两日游。
[规划模型] 第 1 次 超时
[规划模型] 第 2 次 超时
[规划模型] 第 3 次 超时
[备用模型] 第 1 次 成功
[回复] 简版行程：西湖、杭州博物馆各一天。
```

## 2. 切换模型

看 TravelRouter 的 wrap_model_call。先取最近一条用户消息，避免把工具返回值当成问题。

```python
question = next(m.text for m in reversed(request.messages) if isinstance(m, HumanMessage))
if "规划" in question:
    request = request.override(model=self.planner)
return handler(request)
```

默认使用 fast。出现“规划”时，为本次请求选择 planner。下一轮模型调用仍会重新判断。示例用关键词方便复现，实际应用也可以读取 6.2 的业务分类字段。

## 3. 组合重试和降级

```python
agent = create_deep_agent(
    model=fast,
    middleware=[
        TravelRouter(planner),
        ModelFallbackMiddleware(backup, fallback_on=(TimeoutError,)),
        ModelRetryMiddleware(
            max_retries=2,
            retry_on=(TimeoutError,),
            on_failure="error",
            initial_delay=0,
        ),
    ],
)
```

按 6.1 的包装顺序，先注册的中间件在外层。

```text
TravelRouter 选择模型
└── ModelFallbackMiddleware 捕获重试耗尽后抛出的超时
    ├── ModelRetryMiddleware → 选中的模型，最多 3 次
    └── ModelRetryMiddleware → 备用模型，最多 3 次
```

- **重试**。首次调用加两次重试。只重试这次模型调用，已经完成的工具不会因此重新执行。
- **降级**。保留 on_failure="error"，让内层抛出异常。默认的 "continue" 会返回错误消息，外层收不到该异常。
- **顺序**。路由放最外层，避免备用请求被重新切回规划模型。备用模型也经过重试层，两者一直超时最多调用 6 次，最后抛出异常。

## 4. 自己验证

把 max_retries 从 2 改成 0，再运行 retry。规划模型第一次超时后就会切到备用模型。实验后改回 2。

接入方舟时，把三个 DemoModel 换成已配置的模型实例。按 SDK 实际抛出的异常配置 retry_on 和 fallback_on，例如 OpenAI SDK 的 APITimeoutError。将客户端 max_retries 设为 0 可避免叠加重试。示例的零等待仅用于离线测试，线上建议使用退避等待。

## 5. 对照本地源码

在项目根目录打开 .venv/lib/python3.12/site-packages/langchain/agents/middleware/ 下的两个文件。

- model_retry.py 的 wrap_model_call（约 243 行）循环执行 handler(request)，失败后根据 retry_on 决定是否继续。约 210 行处理最终异常。
- model_fallback.py 的 wrap_model_call（约 428–452 行）先调用原模型，捕获匹配的异常后通过 override(model=fallback_model) 改用备用模型。

[上一节 6.2](02-custom-middleware.md) · [第六阶段目录](README.md) · [下一节 6.4 工具调用控制](04-tool-control.md)
