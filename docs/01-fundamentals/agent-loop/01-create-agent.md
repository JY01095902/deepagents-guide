# 1.3.1 create_agent() 怎样构建执行图

用一个问题区分两个阶段。执行 `agent = create_agent(...)` 时，框架已经知道工具有哪些。等到用户发来“明天去上海带伞吗？”，模型才决定这次是否查天气。

## 1. 先看同一张图的两条路径

从项目根目录运行[离线实验](../../../examples/01-fundamentals/loop_lab.py)。脚本预设模型回复，工具、图、消息合并和检查点实际运行。无需方舟 Key。

```bash
.venv/bin/python examples/01-fundamentals/loop_lab.py direct
.venv/bin/python examples/01-fundamentals/loop_lab.py one
```

两次输出的“边”完全相同。只看“更新”行，direct 只有 model，one 依次为 model、tools、model。

```mermaid
flowchart LR
    S([START]) --> M[model]
    M -->|没有工具请求| E([END])
    M -->|有待处理调用| T[tools]
    T -->|返回天气回执| M
```

入口和出口是控制标记。图上的条件边代表可能经过的路径。图结构可以重复使用，每次运行的实际路径由当时的状态决定。

## 2. 按组装顺序读源码

在项目根目录执行下列命令，找到本机安装的实现。下文位置对应 LangChain 1.7.0，行号变化时按函数名搜索。

```bash
.venv/bin/python -c 'import inspect; from langchain.agents import create_agent; print(inspect.getfile(create_agent))'
```

打开 `langchain/agents/factory.py`。文件开头的同名声明有多种类型重载，实际构建逻辑从第 906 行开始。

| 顺序 | 定位 | 构建时做什么 | 天气示例的结果 |
| --- | --- | --- | --- |
| 1 | 1115–1184，ToolNode | 汇总调用方和中间件提供的工具，准备执行器和包装函数 | get_weather 注册到工具节点 |
| 2 | 1255–1265，_resolve_schemas | 从 Agent 和中间件的字段构建状态、输入、输出 schema，创建 StateGraph | messages 有自己的合并规则 |
| 3 | 1371、1514–1571 | 定义如何绑定工具、组织系统消息、调用模型并转换返回值 | 模型执行函数准备完成，此时还没查天气 |
| 4 | 1632–1734，add_node | 注册 model、有本地工具时的 tools，以及已实现的节点型钩子 | 实验没有额外钩子节点 |
| 5 | 1737–1936 | 确定图入口、每轮入口与出口，连接普通边和条件边 | 模型回答或请求工具，工具执行后通常返回模型 |
| 6 | 1937，compile | 接入检查点等运行组件，生成 CompiledStateGraph | 可调用 invoke、stream、get_state |

伪代码只表达上表中的普通工具路径。真实实现还处理异步、结构化输出和中间件跳转。

```python
graph = StateGraph(AgentState)
graph.add_node("model", model_node)
graph.add_node("tools", ToolNode(tools))
graph.add_edge(START, "model")
graph.add_conditional_edges("model", model_to_tools)
graph.add_conditional_edges("tools", tools_to_model)
agent = graph.compile(checkpointer=saver)
```

## 3. 条件边如何决定下一步

从 `_make_model_to_tools_edge`（2134）向下看。常规路径先定位最后一条 AIMessage 和随后的工具回执，再由 `_pending_tool_call_sends`（2100）排除已有回执的请求。这里要对比调用 ID，同一个工具可以被请求多次。

```text
AIMessage.tool_calls
  ├─ call-1  get_weather(上海)    已收到 call-1 回执 → 跳过
  └─ call-2  get_weather(北京)    暂无回执         → Send 到 tools
```

- 没有工具请求时，通常走结束路径。若配置了 after_agent，还要经过退出钩子。
- 同时有两个待执行调用时，可向同一个 tools 节点发出两个任务。运行 `loop_lab.py two` 可看到下一步为 `('tools', 'tools')`。
- `_make_tools_to_model_edge`（2216）通常让模型解释回执。如果本轮执行的本地工具都配置了 return_direct，或已得到有效结构化结果，可能直接结束。

## 4. 加上 Deep Agents 后图会怎样变

普通模型和工具节点仍在。before_model 等钩子可以增加可见节点，wrap_model_call 则包裹模型执行函数。要观察真实 Deep Agent 的额外节点，运行 [6.1 的图结构实验](../../06-control/01-middleware.md)。

[返回 1.3](../03-agent-loop.md) · [下一页 1.3.2 State](02-state.md)
