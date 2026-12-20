# 4.5 长期记忆 Store

让用户 1001 在新会话中沿用旅行偏好，同时避免把上次的目的地带进新行程。

## 1. 运行三组对照

在项目根目录执行 [store.py](../../examples/04-context/store.py)。无需 API Key。模型回复是占位文本，Store 读写和中间件实际运行。

```sh
uv run --locked --offline python examples/04-context/store.py
```

看每组输出中的 human 行，它们是模型收到的输入。

| 用户 / 会话 | 核对结果 |
| --- | --- |
| 1001 / A | 输入杭州和偏好，应用随后只保存偏好 |
| 1001 / B | 看见自然风景、避开人群和北京，没有杭州 |
| 1002 / B | 仅看见北京三日游的请求 |

第二组有两条 human 输入，但“会话中的用户消息”只有一条。偏好由中间件临时加入，未复制到 B 的历史中。

## 2. 对照数据流

```mermaid
flowchart TD
    A["1001 / A：杭州 + 旅行偏好"] -->|保存会话状态| CA[("检查点 1001:A")]
    A -->|应用只写入偏好| S[("Store：1001 的 travel 记录")]
    B["1001 / B：北京三日游"] --> R["中间件按用户查找"]
    S --> R
    R --> M["模型收到：偏好 + 北京请求"]
    C["1002 / B：北京三日游"] --> N["查找 1002 的记录，未命中"]
    N --> P["模型只收到北京请求"]
```

## 3. 找到三处关键代码

1. `store.put(namespace(alice), "travel", {"text": preference})` 显式写入。示例直接使用已知偏好，没有自动从对话提取。
2. `runtime.store.get(namespace(runtime.context), "travel")` 按用户读取，找不到时返回 None。
3. `request.override(messages=[reference, *request.messages])` 只为本次请求补充读到的偏好。

这里的 namespace 是元组 `("users", "1001", "preferences")`，key 是 `"travel"`，value 是包含偏好文本的字典。Store 的查询路径不含会话 ID，因此同一用户能跨会话复用。检查点的 thread_id 则包含用户和会话，例如 1001:B。实际应用应从可信的登录身份取得用户 ID，并校验会话归属。

## 4. 验证是谁在保存记忆

临时注释掉脚本中的 `store.put(...)` 那一行，重新运行。即使 Checkpointer 仍然开启，1001 的 B 会话也读不到旅行偏好。实验后恢复该行。

每次运行都会新建 InMemoryStore，数据不会跨进程保留。4.7 再演示重启恢复。

[上一节 · 短期记忆](04-checkpointer.md) · [第四阶段目录](README.md) · [下一节 · 记忆文件](06-memory.md)
