# 5.4 上下文隔离与共享

用户说“我喜欢人少的地方。预算 500 元。请安排上海活动。”本节观察普通同步子助手能看到什么，主助手又能拿回什么。

## 1. 对比两种任务描述

在项目根目录运行 [context_sharing.py](../../examples/05-agents/context_sharing.py)。两次都使用预设模型决策，实际执行委派和虚拟文件读写，无需密钥。

```sh
uv run --locked --offline python examples/05-agents/context_sharing.py
uv run --locked --offline python examples/05-agents/context_sharing.py --forward
```

对比两次的 [子助手初始对话]。这行只打印 HumanMessage，不包含子助手自己的系统指令。

| 观察点 | 默认 | --forward |
| --- | --- | --- |
| 初始任务 | 读取简报，写入建议 | 相同任务，另加“我喜欢人少的地方” |
| 预算 500 元 | 未传入 | 未传入 |
| 天气信息 | 读取 /brief.md 后获得 | 相同 |
| 主助手收到的结果 | 简短回执和文件更新 | 相同 |

--forward 是示例程序的开关，只改变 description。回复和文件内容固定，因此两次最终建议相同。

## 2. 追踪两个方向的数据流

```mermaid
sequenceDiagram
    participant M as 主助手
    participant T as task
    participant S as 子助手
    M->>M: p1 写入 /brief.md
    M->>T: p2 提交角色名和任务描述
    T->>S: 新的 HumanMessage 和允许传递的状态
    S->>S: c1 读取 /brief.md
    S->>S: c2 写入 /result.md
    S-->>T: 最终消息和子图状态
    T-->>M: p2 的 ToolMessage 和文件更新
    M->>M: p3 读取 /result.md
```

核对最后两行。主图只有 p1、p2、p3 三条工具回执，没有复制 c1 和 c2。主图文件列表却同时包含两个文件。这里用的是 StateBackend，子图结束后将文件更新合并回主图，不代表并发子任务实时共享可变状态。

## 3. 对照源码

打开项目下的 `.venv/lib/python3.12/site-packages/deepagents/middleware/subagents.py`。

| 行号 | 搜索关键词 | 看什么 |
| --- | --- | --- |
| 452 | _EXCLUDED_STATE_KEYS | messages、todos、structured_response 等字段被排除 |
| 903–936 | _validate_and_prepare_state | 过滤排除字段和私有字段，普通分支使用 description 创建新消息 |
| 972 | _run_subagent | 用准备好的输入运行子图 |
| 841–885 | _return_command_with_state_update | 只回传允许且发生变化的状态字段。普通文本路径取最后一条非空 AI 文本，包装成 ToolMessage 并关联请求 ID |

实验性的 `mode="fork"` 走另一分支，沿用父对话上下文。本节示例使用默认分支。

## 4. 如何选择传递方式

- 当次任务的日期、城市和必要限制：写入 task 的 description。
- 长篇报告和中间资料：写入共同可访问的文件，再传路径。文件正文要读取后才进入模型消息。
- 跨会话的偏好：主助手按用户读取 Store，再传入必要字段；或给子助手配置读取工具及权限。
- 子任务结论：在最终回答中写清结论和交付文件路径。

上下文隔离不能代替访问控制。不要把敏感内容放在子助手可访问的共享文件中。

## 5. 用一个调用 ID 追踪主子图边界

以普通文本委派为例，下面的 ID 是示意值。把它们换成实验输出里的 p1、c1，就能逐条核对。

```mermaid
sequenceDiagram
    participant M as 主图
    participant T as task 工具
    participant C as 天气子图
    participant W as 天气工具
    M->>T: p1，角色 weather，查询上海天气
    T->>C: 过滤状态，以任务描述建立新输入
    C->>W: c1，get_weather 上海
    W-->>C: ToolMessage 关联 c1
    C-->>T: 子图最终消息和更新后的状态
    T-->>M: ToolMessage 关联 p1，附带允许回传的更新
```

在子图里用 c1 查工具回执，在主图里用 p1 查委派结果。如果子图有天气数据，主图只收到“完成”，先检查子图的最后一条回答有没有包含结论。若要传长文，核对双方的后端和文件路径，再确认主图实际调用了 read_file。

拓展到 [5.5 并行实验](05-parallel.md) 时，每个 task 都有自己的外层调用 ID。普通委派返回时才合并子图结果。多个子任务编辑同一文件可能产生冲突，可让它们写不同路径，由主图统一汇总。

[上一节 · Task](03-task.md) · [第五阶段目录](README.md) · [下一节 · 并行与异步执行](05-parallel.md)
