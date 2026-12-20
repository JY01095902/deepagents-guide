# 8.7 API 服务化

将 Deep Agent 放到 FastAPI 后面。用两个固定场景验证普通对话、流式回答和跨请求审批。离线模型按输入生成工具请求，真实执行费用核算、中断和恢复，不访问方舟或 LangSmith，不产生真实订单。

## 1. 启动服务

在项目根目录打开终端 A。项目当前尚未声明 FastAPI 和 Uvicorn。以下两条命令由你按需执行，第一条会安装依赖并更新项目文件。

```bash
uv add fastapi uvicorn
uv run --locked uvicorn travel_app.api:create_app --factory --app-dir examples/08-engineering --host 127.0.0.1 --port 8000
```

打开 [交互文档](http://127.0.0.1:8000/docs)，或在终端 B 运行下列命令。测试期间保持终端 A 运行，完成后按 Ctrl+C。示例用内存检查点，请使用单个进程，重启后原审批不可恢复。

## 2. 普通对话

```bash
curl -sS http://127.0.0.1:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"thread_id":"trip-1","message":"杭州房费460元"}'
```

```json
{"status":"completed","thread_id":"trip-1","answer":"示例制度·杭州住宿：上限 400 元，房费 460 元，超出 60 元。"}
```

试试“上海房费460元”或“北京房费460元”。模型只识别这些固定格式和“预订杭州酒店一晚”，其他输入返回用法提示。

## 3. SSE 流式响应

```bash
curl -N http://127.0.0.1:8000/chat/stream \
  -H 'Content-Type: application/json' \
  -d '{"thread_id":"trip-2","message":"杭州房费460元"}'
```

-N 关闭 curl 输出缓冲。每个事件以空行结束，下面省略部分片段。

```text
event: start
data: {"thread_id": "trip-2"}

event: delta
data: {"text": "示例制度·"}

event: delta
data: {"text": "杭州住宿："}

event: done
data: {"status": "completed", "thread_id": "trip-2", "answer": "示例制度·杭州住宿：上限 400 元，房费 460 元，超出 60 元。"}
```

客户端按顺序拼接 delta.text。done.answer 是完整答案，用来校对或替换，不要再追加一次。离线模型每次返回最多 5 个字符，可能很快输出完。浏览器使用支持 POST 请求体的 fetch 读取响应流，解析时注意网络分块可能跨越事件边界。

| 事件 | 客户端动作 |
| --- | --- |
| start | 开始显示一轮回答 |
| delta | 追加文本 |
| done | 完成本轮 |
| approval | 展示待审批操作，结束当前流，等待用户决定 |
| error | 显示错误并结束，流已开始时不能再更改 HTTP 状态码 |

## 4. 人工审批与恢复

先发送预订请求。在终端 B 中保留下面的变量。

```bash
pending=$(curl -sS http://127.0.0.1:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"thread_id":"trip-3","message":"预订杭州酒店一晚"}')
echo "$pending"
```

确认 status 为 approval_required，actions 包含 book_hotel、杭州和 1 晚。此时尚未提交预订。检查操作内容后提取本次中断 ID。

```bash
approval_id=$(printf '%s' "$pending" | .venv/bin/python -c 'import json,sys; print(json.load(sys.stdin)["interrupt_id"])')
```

批准时执行下方命令。若要拒绝，先把 approve 改成 reject。每笔审批只能提交一次。

```bash
curl -sS http://127.0.0.1:8000/resume \
  -H 'Content-Type: application/json' \
  -d "{\"thread_id\":\"trip-3\",\"interrupt_id\":\"$approval_id\",\"decision\":\"approve\"}"
```

批准返回“模拟预订成功：杭州 1 晚。”，拒绝返回“已拒绝，未提交订单。”。重复提交、传错会话或中断 ID 都返回 HTTP 409。要测试另一种选择，请重新发起预订并取新的 ID。

也可以将第 3 步的 message 改为“预订杭州酒店一晚”。收到 approval 事件后，把该事件中的 thread_id 和 interrupt_id 提交给同一个 /resume 接口。

## 5. 对照代码看请求生命周期

```text
启动服务 → create_app → 构建一次 Agent + InMemorySaver
                           │
POST /chat ─────────────→ ainvoke → completed 或 approval_required
POST /chat/stream ──────→ astream → delta → done 或 approval
                                              ↓
                                      用户审阅工具参数
                                              ↓
POST /resume → 核对 thread_id 和 interrupt_id → Command(resume=...)
                                              ↓
                                      ainvoke → 返回结果
```

- [api_agent.py](../../examples/08-engineering/travel_app/api_agent.py) 复用 8.1 的住宿工具，增加模拟预订工具、离线流式模型和 interrupt_on。这里单独组装异步 Agent，未挂载 8.2 的同步日志中间件。
- [api.py](../../examples/08-engineering/travel_app/api.py) 定义请求结构、会话保护、SSE 编码和三条路由。stream_mode="messages" 只将 AIMessageChunk 的可见文本发送给客户端。流结束后用 aget_state 读取最终状态。
- 审批期间没有 HTTP 请求一直等待。服务端保留检查点，客户端提交新的请求。示例每轮只有一个待审批工具，批量审批需按 6.8 的顺序构造多项 decisions。

## 6. 测试与边界

安装依赖后从根目录运行 [接口集成测试](../../examples/08-engineering/tests/integration/test_api.py)，无需另起服务。

```bash
.venv/bin/python -m unittest discover -s examples/08-engineering/tests/integration -t examples/08-engineering -p 'test_api.py' -v
```

预期 4 项通过。缺少 FastAPI 时会显示 skipped。服务仅用于本地单用户演示。thread_id 和 interrupt_id 用于定位状态，不能证明用户身份。进程内 busy 集合只保护当前进程，同一会话执行中会拒绝新请求。多用户鉴权、跨进程并发和持久化留到后续章节。

[上一节 8.6](06-evaluation.md) · [第八阶段目录](README.md) · [下一节 8.8 多用户与并发管理](08-sessions.md)
