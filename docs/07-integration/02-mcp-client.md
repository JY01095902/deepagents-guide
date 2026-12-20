# 7.2 MCP Client

把一个独立 Python 进程提供的 get_weather 工具注册到 Deep Agent。先跑通，再看适配器如何工作。

## 1. 直接运行

在项目根目录执行。无需安装新包、配置 Key 或手动启动服务。

```bash
uv run --locked --offline python examples/07-integration/mcp_client.py
uv run --locked --offline python examples/07-integration/mcp_client.py --city 上海
```

[客户端](../../examples/07-integration/mcp_client.py) 自动启动 [本地天气服务](../../examples/07-integration/weather_server.py)，退出时关闭进程。默认使用预设的模型请求和模拟天气数据。进程间通信、工具注册、Deep Agent 执行都实际运行。

```text
[stdio →] initialize
[stdio →] notifications/initialized
[stdio →] tools/list
[已发现] ['get_weather']
[stdio →] tools/call {'name': 'get_weather', 'arguments': {'city': '杭州'}}
[ToolMessage] get_weather success 杭州有雨
```

第二条命令应返回“上海晴”。只看到“已发现”说明工具清单已取回。看到 tools/call 和成功的 ToolMessage 才表示调用完成。

## 2. 对照日志读代码

```text
客户端进程                                    天气服务进程
local_tools() ── initialize ────────────────→ 协商版本和能力
              ── notifications/initialized → 通知初始化完成
              ── tools/list ───────────────→ 返回工具描述
adapt(spec) → StructuredTool
create_deep_agent(tools=[weather])
agent.ainvoke() → 模型提出 get_weather
ToolNode → invoke ── tools/call ───────────→ 查询模拟天气
ToolMessage ←────────────────────────────── 返回文本
模型继续回答
```

### 发现和适配

服务端返回工具名称、说明和参数结构。客户端将它们与一个异步调用函数组合起来。

```python
StructuredTool.from_function(
    coroutine=invoke,
    name=spec["name"],
    description=spec["description"],
    args_schema=spec["inputSchema"],
)
```

invoke 在客户端只负责转发参数和读取结果。天气查询逻辑留在服务端。与 7.1 的区别是本节实际通过标准输入输出传输逐行 JSON-RPC 消息。

### 筛选和注册

```python
weather = next(t for t in tools if t.name == "get_weather")
agent = create_deep_agent(model=model, tools=[weather])
result = await agent.ainvoke({"messages": [("user", "查询杭州天气")]})
```

只给模型开放选中的工具。工具使用异步函数，运行时使用 ainvoke。要同时使用本地预算工具，可传 tools=[weather, calculate]。

## 3. 可选：切换到方舟模型

已按 2.2 配置 ARK_MODEL、ARK_API_KEY、ARK_BASE_URL 后再运行。会发起模型请求，可能产生费用。无需开通方舟 web_search。

```bash
uv run --locked python examples/07-integration/mcp_client.py --live
```

模型自主决定是否调用工具。仍然使用本地模拟天气，不能当作实时预报。若提示“本轮模型未调用天气工具”，先用默认模式检查通信链路。

## 4. 可选：使用 LangChain 的 MCPAdapter

本项目 LangChain 1.7.0 的 langchain.mcp 仍为 Beta。当前环境缺少可选依赖 fastmcp。默认模式只为本地教学服务实现必要方法，未支持分页、服务端主动请求和多种内容类型。接入其他服务优先用官方适配器。

以下是可选安装步骤，会修改项目依赖和锁文件。只运行第 1 节无需执行。

```bash
uv add 'langchain[mcp]==1.7.0'
uv run --locked python examples/07-integration/mcp_client.py --adapter
```

对应代码如下，model 沿用已创建的模型。接入本地脚本时传入可信的 Path 对象。HTTP 服务可改传实际的 MCP URL 字符串。

```python
from pathlib import Path
from langchain.mcp import MCPAdapter

server = Path("examples/07-integration/weather_server.py").resolve()
async with MCPAdapter(server) as adapter:
    tools = await adapter.list_tools()
    weather = next(t for t in tools if t.name == "get_weather")
    agent = create_deep_agent(model=model, tools=[weather])
    result = await agent.ainvoke({"messages": [("user", "查询杭州天气")]})
```

适配器接管协议消息，不会打印教学客户端的 stdio 日志。用 ToolMessage 确认结果。该分支未在当前环境实测。

参考 [MCP 初始化规范](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) 和 [LangChain MCP 迁移说明](https://docs.langchain.com/oss/python/migrate/langchain-mcp-adapters)。

[上一节 7.1](01-mcp.md) · [第七阶段目录](README.md) · [下一节 7.3 MCP Server](03-mcp-server.md)
