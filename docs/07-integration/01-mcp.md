# 7.1 MCP 基础认知

## 1. 已经有 Tool Calling，为什么还需要 MCP？

回到 2.5 的天气工具。模型能提出“调用 get_weather，城市为杭州”。Agent 应用还需要知道有哪些工具、各自接受哪些参数，以及如何把请求送到实际执行工具的系统。

| 问题 | 谁负责 |
| --- | --- |
| 杭州要带伞吗？需要哪个工具？传什么参数？ | 模型通过 Tool Calling 表达选择 |
| 天气服务提供哪些工具？参数格式是什么？ | 应用通过 MCP Client 向 Server 发送 tools/list |
| 如何执行所选工具？ | MCP Client 发送 tools/call，Server 调用具体实现 |
| 谁决定允许执行，谁把结果交还模型？ | Agent 应用组织执行流程，服务端也要校验权限 |

如果 get_weather 就是项目中的 Python 函数，直接注册即可。假设差旅助手、客服助手和桌面客户端都要接入同一个天气系统，把工具描述和调用入口集中到一个 MCP Server，各应用就能通过通用客户端接入。天气供应商更换时，只要工具契约保持兼容，通常只需修改服务端。

## 2. 对照两条调用路径

```text
应用准备工具
  直接接入    注册 get_weather 函数
  MCP 接入   Client → tools/list → Server → 返回工具名、说明、参数结构
                       ↓
                 应用把工具说明交给模型
                       ↓
用户问“杭州要带伞吗？” → 模型提出 get_weather(city="杭州")
                       ↓
应用执行工具（可先做 6.4 的权限检查）
  直接接入    → Python 函数
  MCP 接入   → 工具适配器 → Client → tools/call → Server → 天气服务
                       ↓
                 ToolMessage("杭州有雨")
                       ↓
                 模型回答“建议带伞”
```

工具发现可以在初始化时完成。是否刷新工具列表由应用决定。模型提出调用时，通常无需了解 Server 地址或底层传输方式。

## 3. 跑一次离线实验

在项目根目录运行 [tool_vs_mcp.py](../../examples/07-integration/tool_vs_mcp.py)。

```bash
uv run --locked --offline python examples/07-integration/tool_vs_mcp.py
```

```text
[模拟 MCP] tools/list {}
[发现工具] ['get_weather']
[预设 Tool Calling] {'name': 'get_weather', 'args': {'city': '杭州'}}
[直接执行] 杭州有雨
[模拟 MCP] tools/call {'name': 'get_weather', 'arguments': {'city': '杭州'}}
[模拟 MCP 执行] 杭州有雨
```

定位 main 中的 call，把杭州改成上海再运行。两条路径都应返回“上海有雨”。观察 LangChain 的 args 如何映射到 tools/call 的 arguments。

示例用同一个 Python 函数模拟服务端，预设模型请求，只展示方法和参数。省略 JSON-RPC 消息包、初始化和传输，不需要 MCP SDK 或 API Key。7.2 再连接真实服务。

## 4. 分清三个角色

| 角色 | 在旅行助手中的位置 |
| --- | --- |
| Host | 运行 Deep Agent 的应用，管理模型、工具和审批 |
| Client | 应用内负责与某个 MCP Server 通信的组件 |
| Server | 提供天气或交通工具的服务，可在本地或远端运行 |

MCP 全称 Model Context Protocol（模型上下文协议）。消息使用 JSON-RPC 2.0。常见连接方式有 stdio（通过标准输入输出与本地进程通信）和 Streamable HTTP（通过 HTTP 连接服务）。MCP 还可提供 Resources（可读取的数据）和 Prompts（可复用的提示模板）。

## 5. 选哪种接入方式？

- 只有本项目使用的预算计算函数，直接用 @tool。
- 已有稳定的 REST API，且只有一个简单接口，直接封装为工具也可以。
- 已有 MCP Server，或多个不同客户端需要统一发现和调用一组工具，优先考虑 MCP。自行维护服务时要额外处理连接、认证和故障。
- 能发现工具不代表有权执行。预订酒店和支付仍需权限校验与审批。

延伸阅读见 [MCP 官方架构说明](https://modelcontextprotocol.io/docs/learn/architecture)，可对照其中的工具发现和调用消息。

[第七阶段目录](README.md) · [下一节 7.2 MCP Client](02-mcp-client.md)
