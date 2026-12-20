# 1.3 Agent Loop 有哪些组成部分？

**Agent Loop 是模型根据执行结果反复决定下一步行动的过程。** 以“明天去上海需要带伞吗？”为例，模型先请求天气预报，程序执行查询，模型再根据返回的降雨概率给出建议。

| 组成部分 | 在 LangChain / LangGraph 中的职责 |
| --- | --- |
| LLM（模型） | 根据当前上下文生成回答或工具调用请求 |
| Messages（消息） | 记录用户问题、模型请求、工具结果和最终回答 |
| Tools（工具） | 执行查询天气等具体操作 |
| State（状态） | 在节点间传递消息列表及其他任务数据 |
| Reducer（合并函数） | 决定如何把节点返回的增量写入状态。默认的 `add_messages` 追加新 ID 的消息，替换相同 ID 的消息 |
| Routing（路由） | 根据模型输出和执行状态决定下一个节点或结束流程 |

下面的伪代码展示常规路径。实际的 `create_agent()` 用图节点和条件边表达这个循环。

```python
messages = [HumanMessage("明天去上海需要带伞吗？")]

for step in range(max_steps):
    reply = model.invoke(messages)
    messages = add_messages(messages, [reply])

    if not reply.tool_calls:
        return reply.content

    for call in reply.tool_calls:
        result = tools[call["name"]].invoke(call["args"])
        observation = ToolMessage(content=result, tool_call_id=call["id"])
        messages = add_messages(messages, [observation])

raise RuntimeError("达到执行步数上限")
```

这里有两种 ID。消息的 `id` 用来合并消息，`tool_call_id` 用来把工具结果对应到模型发出的某次请求。

## 如何理解 ReAct

经典 ReAct 让推理、行动和观察交替发生。可以从工具请求和回执理解同样的控制流程，无需模型输出固定格式的 Thought 文本。Deep Agents 在这个循环上加入中间件和工具，执行路径还可以包含审批、跳转和提前结束。

```mermaid
flowchart TD
    I["用户问题"] --> M["模型读取当前上下文"]
    M --> Q{"有待执行的工具调用吗？"}
    Q -->|没有| E["返回回答"]
    Q -->|有| T["执行工具，生成对应回执"]
    T --> S["合并消息和其他状态更新"]
    S --> M
```

模型重复请求同一工具时，可以在 [6.5](../06-control/05-execution-limits.md) 限制调用次数、预算或时间。

## 按问题继续阅读

1. [1.3.1 create_agent 如何构建执行图](agent-loop/01-create-agent.md) · 节点和条件边从哪里来？
2. [1.3.2 State 如何合并 messages](agent-loop/02-state.md) · 为什么两个工具结果都保留了？
3. [2.7.1 invoke 如何运行这张图](../02-quickstart/07-invoke.md) · 实际执行发生在哪一层？

---

[上一节 · 工具调用](02-tool-calling.md) · [章节目录](README.md) · [下一节 · Deep Agents 的角色](04-deep-agents.md)
