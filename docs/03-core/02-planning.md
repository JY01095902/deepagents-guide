# 3.2 Planning 自主任务规划

在项目根目录运行 [planning.py](../../examples/03-core/planning.py)。沿用 [2.2 的方舟配置](../02-quickstart/02-model.md)。每次运行可能多次请求真实模型并产生费用，天气仍使用 3.1 的本地模拟数据。

## 1. 先问一个简单问题

```sh
uv run --locked python examples/03-core/planning.py "明天去上海需要带伞吗？"
```

看终端里的天气结果和回答。模型可能直接查询并回答，跳过任务清单。

## 2. 再给一个复杂目标

```sh
uv run --locked python examples/03-core/planning.py "明天起我有三天假，北京、上海、杭州任选一座。想尽量避雨，每天安排一次户外活动，并准备雨天备选方案。去哪最合适？"
```

观察两次运行的差别。可以直接修改引号里的需求，无需改代码。旧版离线演示和 --live 开关已移除。

## 3. 看懂输出

| 标记 | 怎么看 |
| --- | --- |
| `[计划]` | 主智能体的清单发生变化时，显示完整任务列表。pending 表示待办，in_progress 表示进行中，completed 表示完成 |
| `[天气]` | 核对实际查询了哪些城市、覆盖几天 |
| `[回答]` | 检查建议是否符合天气和出行需求 |

先看 `[工具请求]`。只有 get_weather 时，主智能体直接查天气，仍可能在回答中列出行程。若有 write_todos 却没有非空清单，检查 `[工具错误]` 和 `[调用格式异常]`，也可能写入了空列表。复杂任务也不保证触发清单。

## 4. 对照代码

- `TodoListMiddleware()` 提供任务管理指导和 `write_todos` 工具。模型决定是否调用、写入哪些任务以及何时更新。
- `get_weather` 独立查询天气。把任务标成完成不会自动触发查询。
- `stream_mode="values"` 读取状态。示例比较前后两份 `todos`，只打印变化的非空清单。

## 5. 一份计划怎么写入 State

```mermaid
flowchart TD
    M["模型收到任务和工具说明"] --> D{"本轮是否请求 write_todos"}
    D -->|否| O["直接回答或调用天气工具"]
    D -->|是| T["工具接收模型生成的完整 todos"]
    T --> C["Command 同时更新 todos 和 messages"]
    C --> V["values 中出现新清单"]
    V --> N["模型继续选择下一步"]
```

在 langchain/agents/middleware/todo.py 中，先看 TodoListMiddleware.wrap_model_call（231）如何加入指导，再看 _write_todos（153）如何返回 Command。工具写入传入的任务列表，同时创建一条带 tool_call_id 的 ToolMessage。下次更新清单时应包含仍需跟踪的其他任务。

因此排查“未观察到非空任务清单”时，先找主模型的 tool_calls，再找相同 ID 的回执，最后看主状态 todos。三者分别证明提出请求、收到执行结果、实际写入清单。子智能体自己的清单不一定回传。

[上一节 · 工具进阶](01-tools.md) · [第三阶段目录](README.md) · [下一节 · 文件系统](03-filesystem.md)
