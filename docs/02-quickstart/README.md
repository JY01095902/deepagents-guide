# 02 快速入门

目标是运行第一个 Deep Agent，并能看懂它的执行过程。

| 章节 | 核心问题 |
| --- | --- |
| [2.1 环境搭建](01-environment.md) | 如何检查 Python、uv 和项目依赖？ |
| [2.2 模型接入](02-model.md) | 如何通过火山方舟接入 DeepSeek Flash？ |
| [2.3 创建第一个 Agent](03-first-agent.md) | 如何使用 `create_deep_agent()`？ |
| [2.4 System Prompt](04-system-prompt.md) | 如何定义角色和行为？ |
| [2.5 自定义工具](05-custom-tools.md) | 如何让模型调用天气查询工具？ |
| [2.6 调用与流式输出](06-streaming.md) | 如何使用 `invoke()` 和 `stream()`？ |
| [2.7 执行过程观测](07-observe.md) | 如何追踪消息、工具调用和循环？ |

[源码实验 2.7.1](07-invoke.md) · 从 agent.invoke() 跟到 LangGraph 执行循环。

## 阶段实践

构建天气助手，支持自然语言查询、多城市天气对比和流式回答。通过执行记录确认模型调用了哪些工具、拿到了什么结果。

按章节顺序操作。每节先给出操作步骤和预期结果，遇到问题再查文末的排错表。

[返回学习路线](../../README.md)
