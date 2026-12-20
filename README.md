# Deep Agents 学习路线

1. [基础认知](docs/01-fundamentals/README.md) — 理解 Agent 的运行机制
2. [快速入门](docs/02-quickstart/README.md) — 构建第一个 Deep Agent
3. [核心能力](docs/03-core/README.md) — 工具、规划、文件系统
4. [上下文与记忆](docs/04-context/README.md) — 上下文管理、长期记忆
5. [多智能体协作](docs/05-agents/README.md) — Subagents、Skills
6. [执行控制](docs/06-control/README.md) — Middleware、人工审批
7. [生态集成](docs/07-integration/README.md) — MCP、RAG、Sandbox
8. [工程化](docs/08-engineering/README.md) — 调试、评估、部署

## 源码与执行流程速查

第一次阅读按上面的章节顺序学习。想跟踪一次真实执行时，从 [离线天气实验](examples/01-fundamentals/loop_lab.py) 开始，在完成 [2.1 环境搭建](docs/02-quickstart/01-environment.md) 后从项目根目录运行。

```bash
.venv/bin/python examples/01-fundamentals/loop_lab.py two
```

| 想弄清的问题 | 阅读入口 |
| --- | --- |
| 图在哪里建好，节点返回的消息怎么合并 | [1.3.1 建图](docs/01-fundamentals/agent-loop/01-create-agent.md) → [1.3.2 State](docs/01-fundamentals/agent-loop/02-state.md) |
| invoke 如何进入 LangGraph | [2.7.1 执行时序与断点](docs/02-quickstart/07-invoke.md) |
| 计划和文件写到哪里 | [3.2 任务清单](docs/03-core/02-planning.md) → [3.4 文件后端](docs/03-core/04-backends.md) |
| 重启后怎样恢复状态 | [4.4 检查点](docs/04-context/04-checkpointer.md) → [4.7 持久化](docs/04-context/07-persistence.md) |
| 多个子任务怎样传递和汇总结果 | [5.4 主子图边界](docs/05-agents/04-context.md) → [5.5 并行调度](docs/05-agents/05-parallel.md) |
| 审批在哪里暂停、怎样继续 | [6.1 中间件](docs/06-control/01-middleware.md) → [6.6 审批](docs/06-control/06-human-in-the-loop.md) → [6.7 恢复](docs/06-control/07-interrupt-resume.md) |
| MCP、检索和沙箱如何一起工作 | [7.8 从查询到报表](docs/07-integration/08-trip.md) |
| 如何从错误节点重新执行、跨实例恢复 | [8.4 命令行调试](docs/08-engineering/04-debugging.md) → [8.4.1 Studio](docs/08-engineering/04-studio.md) → [8.11 多实例部署](docs/08-engineering/11-capstone.md) |

源码路径以 .venv/lib/python3.12/site-packages 为根。本文对照 Deep Agents 0.7.53、LangChain 1.7.0、LangGraph 1.3.5。升级后优先按函数名定位。执行流程图使用 Mermaid 或纯文本，Markdown 阅读器需支持 Mermaid 才能渲染相应图表。
# deepagents-guide
