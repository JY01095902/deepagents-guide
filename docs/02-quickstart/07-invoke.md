# 2.7.1 从 agent.invoke() 跟到 LangGraph

应用调用 agent.invoke(inputs) 会运行整张图。图里的模型节点调用 model.invoke(messages) 只请求一次模型。一次用户请求可能经过多次模型调用。

## 1. 在本机找到实际入口

从项目根目录运行。示例沿用 [1.3 的天气实验](../../examples/01-fundamentals/loop_lab.py)，不请求外部模型。

```bash
PYTHONPATH=examples/01-fundamentals .venv/bin/python - <<'PY'
import inspect
from loop_lab import build
agent = build("one")
for method in (agent.invoke, agent.stream):
    print(method.__qualname__, inspect.getfile(method), inspect.getsourcelines(method)[1])
result = agent.invoke({"messages": [("user", "明天去上海带伞吗？")]},
                      {"configurable": {"thread_id": "debug"}})
print([m.type for m in result["messages"]])
print(result["messages"][-1].text)
PY
```

应找到 Pregel.invoke 和 Pregel.stream，最后得到 ['human', 'ai', 'tool', 'ai']。Pregel 是 LangGraph 的图执行引擎。LangChain 提供建图函数、节点实现和消息类型，LangGraph 在运行时调度这些节点。

## 2. 一次调用的执行顺序

```mermaid
sequenceDiagram
    participant U as 应用
    participant G as LangGraph
    participant M as model 节点
    participant T as tools 节点
    U->>G: agent.invoke 输入和配置
    G->>G: stream 初始化状态并安排首步
    G->>M: 传入用户消息
    M-->>G: AIMessage 请求天气
    G->>G: 合并消息，安排工具任务
    G->>T: get_weather 上海
    T-->>G: ToolMessage 大雨
    G->>G: 合并回执，安排下一轮
    G->>M: 传入包含工具结果的历史
    M-->>G: AIMessage 建议带伞
    G-->>U: 返回最终输出状态
```

## 3. 按这个顺序打断点

打开项目虚拟环境的 site-packages，以下位置对应 LangGraph 1.3.5 和 LangChain 1.7.0。

| 源码 | 停下来检查 |
| --- | --- |
| langgraph/pregel/main.py:4001、4056、4078 | invoke 消费 stream。默认 values 模式保留最新结果，另行处理暂停信息。v1 和 v2 事件格式不同 |
| 同文件 3123，loop.tick() | 有没有下一步可执行的任务？查看 loop.tasks 中的任务名 |
| 同文件 3126，runner.tick() | 执行本步任务，可能同时派发多个工具 |
| langchain/agents/factory.py:1541、1514 | model_node 构造 ModelRequest，包装链末端绑定工具并调用模型 |
| langgraph/prebuilt/tool_node.py:835 | ToolNode 解析工具参数，运行本地函数，返回回执或状态更新 |
| langgraph/pregel/main.py:3143 | after_tick 提交本步写入，按配置保存检查点。再回到 tick 判断下一步 |

ainvoke 使用异步流，查看同文件 3594 附近的循环和 runner.atick。异步让等待期间的其他协程继续工作。要逐段展示内容，调用方还需消费 astream 的事件。

## 4. 我们自己写了哪部分观测代码

[observe.py](../../examples/02-quickstart/observe.py) 负责选择事件并打印。框架负责发出事件、运行工具和更新状态。

| 想回答的问题 | 观察方式 |
| --- | --- |
| 谁刚完成、写入什么 | updates |
| 合并后有哪些消息 | values |
| 模型输出了哪些文本片段 | messages，按节点和消息类型过滤 |
| 工具执行到哪一步 | 工具主动通过 stream writer 写入 custom 事件，见 [2.6](06-streaming.md) |
| 上次停在哪个节点 | 配置 Checkpointer 后读取 get_state(config).next |

[返回 2.7](07-observe.md) · [1.3.1 建图](../01-fundamentals/agent-loop/01-create-agent.md) · [1.3.2 状态合并](../01-fundamentals/agent-loop/02-state.md)
