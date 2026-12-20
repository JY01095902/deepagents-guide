# 6.1 Middleware 怎样进入 LangGraph 执行图

运行同一张图，比较“查天气再回答”和“直接回答”。模型回复预设，图调度、中间件和本地工具实际执行。无需密钥。

## 1. 运行两次，先看节点，再看执行顺序

在项目根目录执行 [middleware_trace.py](../../examples/06-control/middleware_trace.py)。

```sh
uv run --locked --offline python examples/06-control/middleware_trace.py
uv run --locked --offline python examples/06-control/middleware_trace.py --direct
```

第一段用 agent.get_graph() 打印节点和边，问号标记条件边。第二段是这次调用实际经过的 Hook。两个命令的图结构相同，经过的路径不同。

| Trace 的方法 | 注册位置 | 查天气 | 直接回答 |
| --- | --- | ---: | ---: |
| before_agent | 进入执行图后的节点 | 1 | 1 |
| before_model | 模型节点前 | 2 | 1 |
| wrap_model_call | model 内部 | 2 | 1 |
| after_model | 模型节点后 | 2 | 1 |
| wrap_tool_call | tools 内部，每个工具请求分别执行 | 1 | 0 |
| after_agent | 退出前的节点 | 1 | 1 |

箭头 → 和 ← 是同一次包裹调用的入口与出口。表中的次数仅对应这两个正常完成的示例。

## 2. 对照本次天气查询的路径

```mermaid
flowchart TD
    S([START]) --> P[PatchToolCallsMiddleware.before_agent]
    P --> A[Trace.before_agent]
    A --> B[Trace.before_model]
    B --> M["model 内部：wrap_model_call → 模型"]
    M --> D[Trace.after_model]
    D -->|请求 weather| T["tools 内部：wrap_tool_call → weather"]
    T --> B
    D -->|直接回答| E[Trace.after_agent]
    E --> N[_ParentNotifierMiddleware.after_agent]
    N --> F([END])
```

图中只画了实测走过的路径。终端还会列出 after_model 到 before_model 的候选条件边。路由函数在运行时决定走哪条边，条件边本身不增加一个推理节点。

## 3. 沿本地源码看构图过程

以项目 .venv/lib/python3.12/site-packages 为根目录。行号对应当前依赖版本。

| 顺序 | 位置 | 搜索关键词与作用 |
| --- | --- | --- |
| 1 | deepagents/graph.py:1042、1072 | _apply_custom_middleware 按名称合并中间件，传给 create_agent |
| 2 | langchain/agents/factory.py:1115、1184 | 判断类是否重写同步或异步方法，按 Hook 分组 |
| 3 | 同文件 1162、1235、1564 | 把工具包装函数交给 ToolNode，把模型包装链放入 model_node |
| 4 | 同文件 1632–1734 | 用 RunnableCallable 包装节点函数，按“中间件名.方法名”调用 graph.add_node |
| 5 | 同文件 1737–1925 | 确定入口、循环入口、循环出口和最终出口，再连接普通边与条件边 |
| 6 | 同文件 1937 | graph.compile() 返回可执行图 |

同类中间件按 [A, B] 注册时，常规路径的 before 顺序为 A → B，after 为 B → A。wrap 在双方各调用一次 handler 时表现为 A 进入 → B 进入 → 实际调用 → B 返回 → A 返回。

## 4. 看懂 handler

在 Trace.wrap_model_call 中找到 response = handler(request)。handler 代表包装链的下一层。最后一层调用模型。对照 Trace.wrap_tool_call 中的同名参数，最后一层执行工具。保留这两个方法的返回值，否则下游无法正常取得结果。

[第六阶段目录](README.md) · [下一节 6.2 自定义 Middleware](02-custom-middleware.md)
