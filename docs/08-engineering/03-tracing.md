# 8.3 Tracing 链路追踪

延续 8.2 的住宿核算。目标是找到同一请求的两次模型调用和一次工具执行，核对它们的输入、输出、时间与 Token。

## 1. 先在本地看调用树

在项目根目录执行，无需新增依赖。local 使用 LangChain 回调收集运行树，不向 LangSmith 上传。

```bash
uv run --locked --offline python examples/08-engineering/main.py --trace local
```

一次实测片段如下，时间会随运行变化。

```text
hotel-check [chain] 8.70 ms
  PatchToolCallsMiddleware.before_agent [chain] 0.16 ms
  model [chain] 3.90 ms
    DemoModel [llm] 0.38 ms
  tools [chain] 1.44 ms
    check_hotel [tool] 0.54 ms
  model [chain] 1.50 ms
    DemoModel [llm] 0.22 ms
  _ParentNotifierMiddleware.after_agent [chain] 0.15 ms
[Token] 模型未返回用量
```

Trace 是一条完整链路，Run 是树中的一次执行。第一个 model 决定调用工具，第二个 model 读取工具结果。父节点耗时包含子节点，3.90 ms 已包含 0.38 ms。并行分支还可能重叠，整次耗时直接看根节点。

## 2. 配置 LangSmith

1. 登录 [LangSmith](https://smith.langchain.com/)，进入 Settings → API Keys，按[官方步骤](https://docs.langchain.com/langsmith/create-account-api-key)创建密钥。
2. 在项目根目录的 .env 增加以下两行，保留原有的 ARK 配置。先替换占位符。

```dotenv
LANGSMITH_API_KEY=替换为你的LangSmith密钥
LANGSMITH_PROJECT=deepagents-demo
```

3. 密钥关联多个工作区时设置 LANGSMITH_WORKSPACE_ID。非美国区账号按[区域说明](https://docs.langchain.com/langsmith/trace-with-langchain)配置 LANGSMITH_ENDPOINT。系统环境变量优先。
4. 本例通过 tracing_context 按请求开启，无需设置全局 LANGSMITH_TRACING。默认和 local 模式显式关闭 LangSmith 追踪。

**上传前确认数据范围。** smith 模式可能发送系统提示、问题、工具参数、结果和模型回答。8.2 的日志字段白名单只约束日志。请先用虚构数据验证。

## 3. 上传一条可复现的链路

```bash
uv run --locked python examples/08-engineering/main.py --trace smith --logs
```

这里仍用离线模型，只有 LangSmith 需要联网。终端会打印 Request ID 和 Trace ID。本例为顶层调用复用同一 UUID，前者不带连字符。终端打印调用树只说明本地执行完成，是否写入成功以控制台为准。

1. 在 LangSmith 找到 deepagents-demo 对应的 Agent 和环境，进入 Tracing → Traces。若界面显示项目列表，先选 deepagents-demo。
2. 按时间、根运行名称 hotel-check 或标签 lesson-8.3 定位，打开记录。核对 Metadata 中的 request_id 与日志一致。
3. 在 Trajectory 浏览调用过程，切到 Details（快捷键 D）。展开第一个 model 下的 DemoModel，查看输出中的 check_hotel 请求。
4. 选择 tools 下的 check_hotel。核对输入杭州、460，输出上限 400 元、超出 60 元。查看该 Run 的起止时间和耗时。
5. 展开第二个 model，检查输入里是否有对应的 ToolMessage。若工具正确但回答错误，重点比较此处的输入和输出。

本例无 thread_id，使用 Traces 查看即可。参考 [LangSmith 查看链路](https://docs.langchain.com/langsmith/view-traces)。

## 4. 用真实模型观察 Token

配置好 2.2 的方舟环境变量后运行。会向方舟和 LangSmith 发送数据，并可能产生费用。

```bash
uv run --locked python examples/08-engineering/main.py --live --trace smith --logs
```

- 选根节点看总耗时与汇总 Token。选每个 llm 子运行看 Input、Output 和 Total。不要把根与子运行的汇总重复相加。
- 第二轮输入通常包含历史消息和工具返回的条款。比较两轮输入，判断上下文增加了多少。真实模型自主决定是否调用工具，执行路径可能不同。
- 对照 8.2 的 model.end 日志。终端摘要只汇总最终消息列表中含 usage_metadata 的消息，复杂子任务或重试可能无法全部覆盖。
- 缺少 Token 不代表免费。先检查是否传入 --live、模型响应是否包含 usage_metadata。若有用量但无费用，检查 LangSmith 是否匹配该方舟模型的定价。参考 [Token 与费用统计](https://docs.langchain.com/langsmith/cost-tracking)。

若只想看真实模型的本地运行树，使用 --live --trace local。此时仅模型调用需要联网。

## 5. 对照实现

- [main.py](../../examples/08-engineering/main.py) 解析命令行参数，只有 smith 才读取 [SmithConfig](../../examples/08-engineering/travel_app/config.py)。
- [service.py](../../examples/08-engineering/travel_app/service.py) 创建请求上下文，将追踪配置传给 agent.invoke。
- [tracing.py](../../examples/08-engineering/travel_app/tracing.py) 通过 RunCollectorCallbackHandler 收集父子 Run，用 tracing_context 控制上传，退出前等待回调并刷新客户端。
- [test_tracing.py](../../examples/08-engineering/tests/test_tracing.py) 测试本地树和模拟 LangSmith 客户端收到的项目、工具、请求标识。未向真实控制台发送数据。

[上一节 8.2](02-logging.md) · [第八阶段目录](README.md) · [下一节 8.4 Debugging](04-debugging.md)
