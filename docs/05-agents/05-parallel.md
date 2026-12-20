# 5.5 并行与异步执行

问题是“上海明天天气如何？推荐一个室内景点。”两件事互不依赖，可以同时开始。

## 1. 观察执行区间

在项目根目录运行 [parallel_tasks.py](../../examples/05-agents/parallel_tasks.py)。模型请求和回答预设，天气和景点模型分别等待 0.8 秒和 0.5 秒。Deep Agents 实际调度子图，无需密钥。

```sh
uv run --locked --offline python examples/05-agents/parallel_tasks.py
```

| 模式 | 主模型如何发出 task | 检查时间戳 |
| --- | --- | --- |
| serial | 两条 AIMessage，每轮一次 | weather 结束后 places 才开始 |
| sync | 一条 AIMessage 包含两个请求，调用 invoke | 两者都开始后，places 先结束 |
| async | 同一批请求，调用 ainvoke | 两者的等待时间同样重叠 |

看带时间戳的行判断是否重叠。结束后打印的回执是主图历史顺序，未必是实际完成顺序。总耗时包含建图和初始化，首次运行可能偏慢。

## 2. 限制并发

```sh
uv run --locked --offline python examples/05-agents/parallel_tasks.py --limit 1
```

检查 sync 和 async 两组。“同一轮请求”仍有两个 ID，但两个子模型先后执行。示例把参数传给 `config={"max_concurrency": 1}`。这个参数限制执行并发，不能决定模型一次生成几个请求。

## 3. 沿源码追踪一个批次

```mermaid
sequenceDiagram
    participant M as 主模型
    participant G as LangGraph
    participant W as 天气子图
    participant P as 景点子图
    M->>G: 一条 AIMessage，两个 task 调用
    par 同一步调度
        G->>W: call-weather
        W-->>G: 模拟大雨
    and
        G->>P: call-places
        P-->>G: 上海博物馆
    end
    G->>G: 合并本步更新
    G->>M: 两条 ToolMessage，按 ID 配对
```

以下路径相对于项目的 .venv/lib/python3.12/site-packages。行号对应本项目安装版本。

| 源码 | 观察点 |
| --- | --- |
| langchain/agents/factory.py:2126、2168 | _pending_tool_call_sends 为每个尚未处理的普通工具请求创建 Send |
| langgraph/pregel/_runner.py:270、464 | tick 和 atick 分别提交同步和异步任务 |
| langgraph/pregel/_executor.py:79、141–163 | 同步执行器提交工作，异步执行器可通过信号量限制并发 |
| deepagents/middleware/subagents.py:972、1013 | task 和 atask 分别运行对应子图 |
| deepagents/middleware/subagents.py:881 | 每个结果携带原请求的 tool_call_id |
| langgraph/pregel/_loop.py:766 | apply_writes 合并本步状态更新 |

## 4. 迁移到真实助手

在 5.2 的主模型返回消息中逐条检查 `msg.tool_calls`。同一条消息出现多个 task 表示模型批量委派。还需结合时间戳确认实际重叠。若景点筛选必须知道天气结果，就先查天气，再把结果写入下一轮任务描述。

调用方使用 await 可以在等待期间让事件循环处理其他请求。这里主助手仍需等本批普通 task 完成才能综合回答。独立后台任务是另一种机制。

[上一节 · 上下文隔离与共享](04-context.md) · [第五阶段目录](README.md) · [下一节 · 技能系统](06-skills.md)
