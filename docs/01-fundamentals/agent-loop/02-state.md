# 1.3.2 State 与 messages 自动合并

**节点通常只返回本次新增或修改的消息。** LangGraph 根据状态字段上的合并函数，把这些更新写入下一步使用的状态。

## 1. 先看结果

```bash
.venv/bin/python examples/01-fundamentals/loop_lab.py two
```

[实验](../../../examples/01-fundamentals/loop_lab.py) 同时请求两个城市。把终端的“更新”和“状态”排在一起，就能看出工具完成两次，合并后模型只需要再执行一次。

| 步骤 | 本步写入 | 合并后 messages 中的类型 |
| --- | --- | --- |
| 用户输入 | 比较上海和北京 | human |
| model | 一条 AIMessage，含两个请求 | human → ai |
| tools 的两个任务 | 两条 ToolMessage | human → ai → tool → tool |
| model | 一条总结 | human → ai → tool → tool → ai |

```mermaid
flowchart TD
    M["当前状态 human + ai"] --> A["任务一 上海"]
    M --> B["任务二 北京"]
    A --> C["写入 ToolMessage，关联 call-1"]
    B --> D["写入 ToolMessage，关联 call-2"]
    C --> W["按 messages 字段汇总更新"]
    D --> W
    W --> R["按消息 ID 合并"]
    R --> N["下一次 model 读取四条消息"]
```

这里的一个执行步可以包含多个并行任务。看见两次 tools 更新，不能据此判断任务实际完成的先后顺序。配对时使用 tool_call_id。

## 2. 在哪里声明合并规则

打开 `langchain/agents/middleware/types.py` 第 351 行的 AgentState。以下是 messages 的字段声明。

```python
messages: Required[Annotated[list[AnyMessage], add_messages]]
```

list 表示字段值是消息列表。Annotated 附带的 add_messages 告诉图如何把旧值和更新合并。State 还可以有 todos、files 等字段，各自遵循自己的规则。普通单值字段通常接受本步的一次赋值，同一步多个并行写入没有合并规则时可能报 InvalidUpdateError。

## 3. 从声明跟到实际写入

路径以项目虚拟环境的 site-packages 为根，版本为 LangGraph 1.3.5。

| 位置 | 断点处看什么 |
| --- | --- |
| langgraph/graph/state.py:1884、1921，_is_field_binop | 从字段注解识别二元运算符，建立 BinaryOperatorAggregate 通道 |
| langgraph/pregel/_loop.py:742–766，after_tick | 收集本步完成的任务，交给 apply_writes |
| langgraph/pregel/_algo.py:233、318 | 按通道汇总写入，调用 channels[chan].update(vals) |
| langgraph/channels/binop.py:226，update | 使用字段运算符，消息通道还可走索引优化路径 |
| langgraph/graph/message.py:69、225–289 | add_messages 及其辅助函数定位已有 ID，替换或追加 |

把实现简化成等价的阅读模型，忽略类型转换、删除和索引优化。

```python
value = previous_messages
for update in writes_for_messages:
    value = add_messages(value, update)
```

## 4. 同一个 ID 到底指什么

```python
from langchain_core.messages import HumanMessage
from langgraph.graph.message import add_messages

old = [HumanMessage(id="m1", content="去上海")]
fixed = add_messages(old, [HumanMessage(id="m1", content="去北京")])
more = add_messages(fixed, [HumanMessage(id="m2", content="明天出发")])
print([m.content for m in more])  # ['去北京', '明天出发']
```

- 消息 id 标识历史中的一条记录。同 ID 替换原位置，新 ID 追加。缺失 ID 时框架可生成 ID，内容相同的消息仍可能出现两次。
- AIMessage.tool_calls 中的 id 标识一次工具请求。相应 ToolMessage 的 tool_call_id 指向它。两条不同工具回执应有各自的消息 id。
- thread_id 用来定位同一会话的检查点。它不参与消息去重。

实验最后的 `5 5 6` 分别是原始数量、同 ID 改写后的数量、新 ID 追加后的数量。直接调用 add_messages 只返回列表。要改变已保存的执行历史，请用 [8.4 的 update_state 分支实验](../../08-engineering/04-debugging.md)。

[上一页 1.3.1 建图](01-create-agent.md) · [返回 1.3](../03-agent-loop.md) · [1.4 Deep Agents](../04-deep-agents.md)
