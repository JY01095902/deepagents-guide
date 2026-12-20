# 2.7 执行过程观测

在项目根目录运行 [observe.py](../../examples/02-quickstart/observe.py)。每次运行都会请求方舟模型，可能产生费用，天气数据仍为本地模拟。

## 1. 看一次天气查询

```sh
uv run --locked python examples/02-quickstart/observe.py "明天去上海需要带伞吗？"
```

如果模型调用了工具，找出下面三类记录。

| 记录 | 观察什么 |
| --- | --- |
| `[model] 请求` | 工具名、城市和调用 ID |
| `[tools]` | 用相同 ID 找到对应结果 |
| `[状态]` | 消息列表如何从 human 变成 human → ai → tool → ai |

`[调用]` 和 `[返回]` 来自 2.5 的工具内部打印。同一条预报又出现在 `[tools]` 中，并不代表工具执行了两次。

## 2. 对比普通对话

```sh
uv run --locked python examples/02-quickstart/observe.py "你好，用一句话介绍自己"
```

如果模型直接回答，最后一行通常是 `[状态] human → ai`。模型自主选择工具，执行路径可能不同。

## 3. 对照代码

找到 `stream_mode=["updates", "values"]`。同一次执行会返回两种事件。示例从 updates 里挑出节点新增的消息，从 values 的完整状态里只打印消息类型。连续几行状态相同，可能是其他字段更新了。

## 4. 跟进执行引擎

[2.7.1 从 agent.invoke() 跟到 LangGraph](07-invoke.md) 用离线实验定位模型调用和状态合并的断点。

[上一节 · 调用与流式输出](06-streaming.md) · [快速入门目录](README.md) · [下一阶段 · 核心能力](../03-core/README.md)
