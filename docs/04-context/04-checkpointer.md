# 4.4 短期记忆 Checkpointer

第一轮告诉助手旅行偏好，第二轮只发送追问。观察框架是否自动恢复第一轮对话。

## 1. 运行离线对照实验

在项目根目录执行 [checkpointer.py](../../examples/04-context/checkpointer.py)。无需密钥。示例使用 4.1 的离线模型打印实际输入，回复是占位文本。

```sh
uv run --locked --offline python examples/04-context/checkpointer.py
```

## 2. 找到两组输出中的“第 2 次模型调用”

两组都使用会话 A，第二次只传入“我刚才说过什么旅行偏好？”。检查模型输入中是否还有“我喜欢自然风景，想避开人群。”

| 场景 | 追问时能看到之前的偏好吗 | 回答后消息数 |
| --- | --- | --- |
| 不配置 Checkpointer，仍用 A | 看不到 | 2 |
| 使用 InMemorySaver，继续 A | 能看到 | 4 |
| 共用同一个 InMemorySaver，切换到新会话 B | 看不到 | 2 |

这里每轮只有一问一答。出现工具调用时，消息数会更多。

## 3. 给已有的 Agent 加上会话记忆

在已经初始化好 model 的代码中，创建一次 saver 和 Agent。以下片段用于接入自己的模型，直接运行实验只需要第 1 步。

```python
from deepagents import create_deep_agent
from langgraph.checkpoint.memory import InMemorySaver

saver = InMemorySaver()
agent = create_deep_agent(model=model, checkpointer=saver)
config = {"configurable": {"thread_id": "A"}}

agent.invoke({"messages": [("user", "我喜欢自然风景，想避开人群。")]}, config=config)
result = agent.invoke({"messages": [("user", "我刚才说过什么旅行偏好？")]}, config=config)
print(result["messages"][-1].text)
```

只传本轮新消息。每次请求都重新创建 InMemorySaver 会丢失之前的内存记录。thread_id 标识对话，同一个人可以有多个对话。

## 4. 查看检查点里的状态

```python
snapshot = agent.get_state(config)
print([m.type for m in snapshot.values["messages"]])
```

```mermaid
flowchart TD
    A["第二次调用：会话 A"] --> B["读取 A 的最新检查点"]
    B --> C["恢复状态，合并新问题"]
    C --> D["组装本轮模型输入"]
    D --> E["生成回答并更新状态"]
    E --> F["保存 A 的新检查点"]
    G["首次调用：会话 B"] --> H["没有 B 的检查点，从新问题开始"]
```

图中只标出关键步骤。LangGraph 在执行步骤之间也会保存检查点。4.3 的摘要控制模型看到多少历史，Checkpointer 则负责恢复图状态。即使保存了全部消息，模型也可能只收到摘要和近期原文。

## 5. 自己验证会话隔离

把脚本中 `ask(agent, "B", QUESTION)` 改为 `ask(agent, "B", "我喜欢逛博物馆。")`，重新运行。检查 B 的模型输入中有没有 A 的偏好，以及 A 保存的消息是否仍为 4 条。

InMemorySaver 随进程结束而丢失。跨会话共享偏好见 4.5，重启后继续原会话见 4.7。

## 6. 一次请求为什么有多个检查点

从项目根目录运行 [天气实验](../../examples/01-fundamentals/loop_lab.py)。它只用一个 thread_id，并且只提交一个用户问题。

```bash
.venv/bin/python examples/01-fundamentals/loop_lab.py one
```

```text
thread_id = lab
  step -1  接收输入              next = __start__
  step  0  用户问题已写入         next = model
  step  1  模型请求查询天气       next = tools
  step  2  已收到“大雨”回执       next = model
  step  3  已保存最终回答         next = ()
```

上面是该实验的实际步骤。换成 two 后，step 1 的 next 有两个 tools，它们属于同一执行步。检查点按图步骤保存，数量不能从用户提问数或工具数直接推断。加中间件可能多出步骤。

在 langgraph/pregel/_loop.py 中对照 after_tick（742）与 _put_checkpoint（1317）。配置保存器后，常规运行会自动安排保存。langgraph/checkpoint/memory/__init__.py 中的 put 保存快照，put_writes 保存任务写入，get_tuple 用于读取。持久化模式会影响写入时机。示例进程结束后内存快照消失。

在聊天应用中，可以把会话 ID 映射为 thread_id。用户 ID 区分归属，checkpoint_id 标识此会话某个历史位置。通过 [8.4](../08-engineering/04-debugging.md) 可从工具调用前的快照重新执行。

[上一节 · 上下文压缩](03-summarization.md) · [第四阶段目录](README.md) · [下一节 · 长期记忆](05-store.md)
