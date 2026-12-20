# 8.2 Logging 日志系统

用 8.1 的住宿核算回答三个问题。一次请求调用了几次模型？哪个工具执行了多久？失败发生在哪一步？

## 1. 运行并保存 JSON 日志

在项目根目录执行。默认离线，使用预设模型请求和真实工具，无需安装依赖。

```bash
mkdir -p workspace/08-logs
uv run --locked --offline python examples/08-engineering/main.py --logs 2>> workspace/08-logs/events.jsonl
uv run --locked --offline python examples/08-engineering/main.py --logs --city 上海 2>> workspace/08-logs/events.jsonl
```

问题和答案走标准输出，--logs 打开的日志走标准错误。2>> 追加到同一个文件。去掉重定向可在终端直接观察。其他程序的警告也可能写入标准错误，下方示例只解析 JSON 行。

## 2. 按 Request ID 查看最后一次请求

```bash
.venv/bin/python - <<'PY'
import json
from pathlib import Path
lines = Path("workspace/08-logs/events.jsonl").read_text().splitlines()
events = [json.loads(line) for line in lines if line.startswith('{"timestamp":')]
rid = next(e["request_id"] for e in reversed(events) if e["event"] == "request.start")
print("request_id", rid)
for e in events:
    if e["request_id"] == rid:
        print(e["event"], e.get("tool", e.get("model", "")), e.get("duration_ms", ""))
PY
```

默认示例每次发出 8 个事件。耗时以毫秒计，每次都会变化。

```text
request.start
  model.start   DemoModel
  model.end     tool_calls=1
  tool.start    check_hotel
  tool.end      tool_status=success
  model.start   DemoModel
  model.end     tool_calls=0
request.end
```

第一轮模型提出工具请求，第二轮读取 ToolMessage 后回答。request.end 的耗时包括图调度、状态合并等开销。计时范围从 ask() 开始，未包含之前的 Agent 构建过程。

## 3. 读懂一条日志

下方为一条工具结束日志，展示时缩短了请求 ID。实际文件每行一个 JSON 对象。

```json
{"timestamp":"2026-12-20T14:22:28.790+00:00","level":"INFO","event":"tool.end","request_id":"f3bd5f1f","tool":"check_hotel","tool_call_id":"hotel-1","tool_status":"success","duration_ms":0.39}
```

| 标识 | 范围 | 用途 |
| --- | --- | --- |
| request_id | 一次 ask 调用 | 串起整次请求中的所有事件 |
| thread_id | 一个会话 | 关联多轮对话和检查点。本节未启用 |
| tool_call_id | 模型提出的一次工具调用 | 配对 tool.start 和 tool.end。离线示例跨请求会重复使用 hotel-1 |

## 4. 代码按职责拆分

1. [main.py](../../examples/08-engineering/main.py) 解析 --logs，在启动时调用 configure_logging。未开启时保留 8.1 的输出。
2. [service.py](../../examples/08-engineering/travel_app/service.py) 每次 ask 创建新的 RequestContext，默认用 UUID 生成 ID。通过 agent.invoke(..., context=context) 传下去。
3. [agent.py](../../examples/08-engineering/travel_app/agent.py) 注册 context_schema=RequestContext 和 middleware=[LoggingMiddleware()]。
4. [observability.py](../../examples/08-engineering/travel_app/observability.py) 中 JsonFormatter 负责序列化，operation 统一记录开始、耗时、结束或错误。两个 Hook 都从 request.runtime.context 读取本次请求的 ID。

```python
with operation(request.runtime.context, "model", model=model) as log:
    response = handler(request)
    # 从响应中提取工具请求数和可用的 Token 用量
    return response
```

计时用 perf_counter()，日志时间用 UTC。模型返回 usage_metadata 时才写入 Token 字段。想观察方舟真实响应，可在已配置 .env 的环境中运行以下命令，可能产生费用。

```bash
uv run --locked python examples/08-engineering/main.py --logs --live
```

## 5. 如何判断失败

- 工具抛异常时记录 tool.error 和 error_type，继续抛给上层。异常传出 ask 时记录 request.error。
- 工具正常返回 status="error" 的 ToolMessage 时也记录 tool.error。模型仍可能调整策略，最终 request.end。
- 用 --city 北京 测试。工具返回“未找到住宿标准”，技术调用成功，仍为 tool.end。业务上缺少制度与工具运行失败需要区分。

日志仅记录选定的元数据，跳过问题原文、工具入参、模型正文、工具结果和异常详情。命令行仍会展示问题与回答；不要将标准输出混入日志。当前实现覆盖同步 invoke，后续异步接口需补充异步 Hook。

## 6. 验证并发和错误处理

```bash
.venv/bin/python -m unittest discover -s examples/08-engineering/tests -t examples/08-engineering -v
```

[日志测试](../../examples/08-engineering/tests/test_logging.py) 让两个请求并发使用同一个 Agent，按 ID 检查各自的事件顺序，并验证异常、工具错误消息和模拟 Token 用量。

[上一节 8.1](01-architecture.md) · [第八阶段目录](README.md) · [下一节 8.3 Tracing](03-tracing.md)
