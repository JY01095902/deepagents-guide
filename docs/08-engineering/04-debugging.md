# 8.4 Debugging 调试与 Time Travel

用户说杭州房费 460 元，标准 400 元，助手却答超出 240 元。先找出错误出现在哪一步，再只改一处输入验证判断。

## 1. 跑一次完整实验

在项目根目录运行 [debug_trip.py](../../examples/08-engineering/debug_trip.py)。脚本关闭 LangSmith 上传，使用离线模型故意把房费写成 640 元。检查点、工具计算、重放和分支均由实际执行图完成。

```bash
uv run --locked --offline python examples/08-engineering/debug_trip.py
```

观察四行关键结果。箭头只统计模型和工具回调，省略中间件。

| 路径 | 实际调用 | 结果 |
| --- | --- | --- |
| 原始 | model → check_hotel → model | 640 − 400 = 240 元 |
| 原样重放 | check_hotel → model | 仍为 240 元 |
| 修正后 | check_hotel → model | 460 − 400 = 60 元 |
| 回查原分支 | 仅读取历史，无新调用 | 原结果仍为 240 元 |

## 2. 先定位检查点

[Agent 工厂](../../examples/08-engineering/travel_app/agent.py) 新增可选参数 checkpointer。调试脚本传入 InMemorySaver，原来的 8.1–8.3 入口保持原行为。

```python
agent = build_agent(offline_model("杭州", 640), lookup, checkpointer=InMemorySaver())
config = {"configurable": {"thread_id": "hotel-debug"}}
```

首次运行后，先保存原分支的最终快照，再找工具执行前的快照。

```python
original = agent.get_state(config)
history = list(agent.get_state_history(config))
before = next(s for s in history if "tools" in s.next)
message = before.values["messages"][-1]
print(message.tool_calls[0])
```

get_state_history 默认从新到旧，示例反转后按执行时间打印。此例只有一轮工具调用。实际有多轮时，结合工具名、调用 ID 和参数筛选。

| 快照字段 | 应该看什么 |
| --- | --- |
| values | 已提交的 State，包括 messages |
| next | 接下来将执行的节点。空元组表示当前没有后续节点 |
| config | 定位该快照的完整配置，含 thread_id 和 checkpoint_id |
| metadata | 步骤编号 step、状态来源 source 等 |
| parent_config | 上一个检查点的配置，可沿分支回溯 |

在本例的 step=2，next=('tools',)。对比用户消息的 460 和 AIMessage.tool_calls 中的 640，错误已在工具执行前出现。不要把 step=2 写死，中间件变化会改变步骤编号。

## 3. 原样重放 Replay

```python
replayed = agent.invoke(None, config=before.config, context=RequestContext())
```

传 None 使用已保存的输入。传入完整快照配置才能指定分支位置。只传 thread_id 通常会读取最新状态。重放会重新执行后续节点，若外部数据或模型输出发生变化，答案也可能变化。

## 4. 修改 State 后创建分支 Fork

```python
call = message.tool_calls[0]
corrected = {**call, "args": {**call["args"], "amount": 460}}
replacement = message.model_copy(update={"tool_calls": [corrected]})
fork = agent.update_state(before.config, {"messages": [replacement]}, as_node="model")
print(agent.get_state(fork).next)
fixed = agent.invoke(None, config=fork, context=RequestContext())
```

- model_copy 保留原 AIMessage.id。messages 的合并规则会按相同消息 ID 替换该条消息。工具调用 ID 也保留，用于关联 ToolMessage。
- as_node="model" 表示把更新视为 model 节点的输出，沿其出边重新路由。本例 next 为 tools。它不会再次调用第一个模型。
- update_state 返回新检查点配置。这里修改的是模型已提出的工具参数，不是修改用户原话。若要验证模型能否自行提取 460，需要从第一个 model 之前重跑并更换故意出错的模拟模型。

```text
用户 460 → model 提出 640 → 检查点 A
                             ├─ 原始执行 → 工具收到 640 → 超出 240
                             ├─ Replay  → 工具收到 640 → 超出 240
                             └─ 更新为 460 → 检查点 B → 工具收到 460 → 超出 60
```

使用 agent.get_state(original.config) 取回原分支。只修改内存中的字典不会创建新检查点。

## 5. 把调试结果变成回归测试

```bash
.venv/bin/python -m unittest discover -s examples/08-engineering/tests -t examples/08-engineering -v
```

[回归测试](../../examples/08-engineering/tests/test_debugging.py) 核对三条分支的最终检查点各不相同，消息没有重复追加，重放跳过了第一次模型调用，原始答案仍可读取。

8.3 的 Trace 用于观察实际调用，8.4 的 Checkpointer 提供可重新执行的状态。本例把所有操作放在同一进程内，脚本退出后检查点消失。若在 Studio 中调试，需在 Studio 连接的 Agent 服务内运行带检查点的线程，独立脚本的内存不会共享。

重放不会撤销已经发生的外部操作。调试下单、支付或发信流程前应替换为模拟工具，避免重复提交。

## 6. 在 Studio 中操作同一个案例

打开 [8.4.1 Studio 图形调试](04-studio.md)，按步骤启动服务、选择节点、修改工具参数并对照两个分支。无需 Studio 时，前五节已经覆盖相同的状态操作。

参考 [LangGraph Time Travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel)。

[上一节 8.3](03-tracing.md) · [第八阶段目录](README.md) · [下一节 8.5 Testing](05-testing.md)
