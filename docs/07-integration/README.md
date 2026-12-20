# 07 生态集成

这一阶段继续扩展旅行助手。用 MCP 接入外部工具，用 RAG 检索私有文档，用 Sandbox 隔离代码执行。

| 章节 | 动手目标 |
| --- | --- |
| [7.1 MCP 基础认知](01-mcp.md) | 对照同一次天气查询，区分 Tool Calling 和 MCP |
| [7.2 MCP Client](02-mcp-client.md) | 连接现有 MCP Server，发现工具并接入 Agent |
| [7.3 MCP Server](03-mcp-server.md) | 将旅行预算函数暴露为工具，供两个 Agent 复用 |
| [7.4 RAG 基础认知](04-rag-basics.md) | 理解 Embedding、向量数据库与语义检索 |
| [7.5 RAG 实践](05-rag-store.md) | 加载、切分、向量化并检索文档 |
| [7.6 Agentic RAG](06-agentic-rag.md) | 让 Agent 自主决定何时检索知识库 |
| [7.7 Sandbox 沙箱](07-sandbox.md) | 在隔离环境执行代码、读写文件 |
| [7.8 综合实践](08-trip.md) | 构建能查差旅制度、调用外部工具和生成报表的出差助手 |

## 阶段实践

给助手一项任务“根据公司差旅制度规划杭州出差行程，查询天气和交通，计算预算并生成 Excel 报表”。

- MCP 提供天气和交通查询工具。
- RAG 找出适用的住宿和交通报销标准。
- Sandbox 运行 Python，计算费用并生成 Excel。

[学习路线](../../README.md) · [开始 7.1](01-mcp.md)
