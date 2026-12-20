# 5.3 Task 任务委派

主模型根据可用角色的说明生成工具调用。框架按 subagent_type 查找对应执行图，用 description 传递本次任务。

## 先看 Subagents 和 task 的关系

`subagents=[weather, attractions]` 注册两个角色。主模型通过一个共用的 `task` 工具调用它们。每个角色内部有自己的模型调用、工具和执行循环。这种模式常称为 Agent as a Tool。

```mermaid
flowchart LR
    M["主模型"] --> A["普通工具：执行函数"]
    M --> T["task：按 subagent_type 查表"]
    T --> W["weather 执行图"]
    T --> P["attractions 执行图"]
    A --> R["ToolMessage"]
    W --> R
    P --> R
    R --> M
```

下面是普通文本委派的伪代码。真实实现还会过滤状态、校验名称并回传更新。

```python
graphs = {"weather": weather_graph, "attractions": attractions_graph}

def task(subagent_type, description):
    child = graphs[subagent_type]
    result = child.invoke({"messages": [("user", description)]})
    return result["messages"][-1].text
```

在本地 `middleware/subagents.py` 搜索 `self.tools = [task_tool]`，可看到中间件向主助手提供的工具列表。角色各自的业务工具不会因此自动注册给主助手。

## 1. 观察工具定义与回执

在项目根目录运行 [task_trace.py](../../examples/05-agents/task_trace.py)。无需密钥。脚本从绑定给模型的 task 工具中提取两个自定义角色的说明。模型请求和结论预设，工具注册、委派、天气查询和回传实际执行。

```sh
uv run --locked --offline python examples/05-agents/task_trace.py
```

- 看 [角色说明]。注册时的 description 向主助手说明角色能做什么。
- 看 [天气助手]。调用时的 description 是这一次的任务，例如“评估上海明天的散步条件。”
- 对照最后两行。请求 id 与回执 tool_call_id 都是 call-01。主图收到分析结论，原始天气数据留在子图的工具消息中。

```mermaid
sequenceDiagram
    participant M as 主模型
    participant T as task 工具
    participant W as weather 子图
    participant G as get_weather
    M->>T: call-01，选 weather 并描述任务
    T->>W: 用任务描述创建 HumanMessage
    W->>G: 查询上海
    G-->>W: 大雨、18°C、降雨概率 90%
    W-->>T: 上海明天大雨，不宜散步
    T-->>M: 主图写入 ToolMessage，关联 call-01
```

## 2. 故意传错角色名

```sh
uv run --locked --offline python examples/05-agents/task_trace.py --unknown
```

任务描述不变，只将角色名改为 unknown。应看到允许的角色 general-purpose、weather、attractions。天气助手不会执行。框架不会根据描述重新猜测角色。

## 3. 看真实模型怎么选（可选）

沿用 [2.2](../02-quickstart/02-model.md) 的方舟配置。下面两条命令可能产生多次模型费用。比较 [委派] 行的角色名和任务描述。模型可以直接回答，也可能选择通用助手。

```sh
uv run --locked python examples/05-agents/subagents_demo.py --live --question "上海明天适合散步吗？"
uv run --locked python examples/05-agents/subagents_demo.py --live --question "上海明天适合散步吗？请给一个室内备选景点。"
```

## 4. 对照本地源码

在 .venv/lib/python3.12/site-packages/deepagents 下打开以下文件。行号对应当前项目版本，升级后可按函数名搜索。

| 入口 | 观察点 |
| --- | --- |
| graph.py:978 | create_deep_agent 注册 SubAgentMiddleware |
| middleware/subagents.py:767、1020 | 拼接角色说明，编译角色执行图，创建一个 task 工具 |
| middleware/subagents.py:938 | task 校验角色名与调用 ID |
| middleware/subagents.py:888、934 | _select_subagent 按名查表，普通子任务用 description 初始化消息 |
| middleware/subagents.py:972、719 | _run_subagent 驱动子图执行 |
| middleware/subagents.py:841、881 | 普通文本结果包装为 ToolMessage，通过 Command 更新主图 |

[上一节 · 子智能体](02-subagents.md) · [第五阶段目录](README.md) · [下一节 · 上下文隔离与共享](04-context.md)
