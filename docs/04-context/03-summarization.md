# 4.3 Summarization 上下文压缩

4.2 按日期筛选行程。本节保留最近的对话原文，把更早的交流归纳成摘要。

## 1. 对比两种触发阈值

在项目根目录运行 [summarization.py](../../examples/04-context/summarization.py)。无需密钥。两次都输入同样的 7 条历史消息，摘要和回答由离线模型预设。阈值判断、历史归档和消息组装由 Deep Agents 执行。

```sh
uv run --locked --offline python examples/04-context/summarization.py
```

| 观察项 | 阈值 20 条 | 阈值 6 条 |
| --- | --- | --- |
| 主模型收到的对话 | 7 条原文 | 1 条摘要消息 + 3 条原文 |
| 加入最终回复后的 State.messages | 8 条 | 8 条 |
| 虚拟文件 | 无 | /conversation_history/ 下的 Markdown 文件 |

搜索第二组输出中的 `<summary>`，确认摘要里有“必须无障碍”。接着确认“第一天想去西湖”和最新的雨天问题仍以原文出现。离线模型预设了摘要内容，不能用来判断真实模型的摘要质量。

## 2. 看懂压缩流程

```mermaid
flowchart TD
    A["7 条历史消息"] --> B{"达到触发阈值？"}
    B -->|否| C["主模型收到 7 条原文"]
    B -->|是| D["较早的 4 条"]
    B -->|是| E["最近 3 条保留原文"]
    D --> F["生成一条摘要消息"]
    D --> G["归档到 Backend"]
    F --> H["主模型收到 4 条消息"]
    E --> H
```

本例使用 StateBackend，归档路径是虚拟路径。程序退出后没有持久化。摘要消息还会包含说明和归档路径，因此短对话即使消息条数变少，Token 数也可能增加。

## 3. 调整保留范围

在脚本里把 `keep=("messages", 3)` 改成 `keep=("messages", 5)`，保存后重跑。第二组应保留最近 5 条原文。离线摘要仍是固定文字，可能与保留的内容重复。实验后可改回 3。

- `trigger` 决定何时尝试压缩。
- `keep` 决定保留多少近期原文。真实对话还需保持工具请求和结果配对。

## 4. 对照项目源码

打开 `.venv/lib/python3.12/site-packages/deepagents/middleware/summarization.py`，搜索 `create_summarization_middleware` 和 `wrap_model_call`。

当前版本的 create_deep_agent 默认注册摘要中间件。模型配置提供整数 max_input_tokens 时，默认按输入预算的 85% 触发，近期原文预算约为窗口的 10%。缺少该信息时，回退到 170000 tokens 触发、保留最近 6 条消息。示例显式替换了默认配置，便于用短对话观察。

[上一节 · 上下文工程](02-engineering.md) · [第四阶段目录](README.md) · [下一节 · 短期记忆](04-checkpointer.md)
