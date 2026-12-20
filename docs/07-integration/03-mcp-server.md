# 7.3 MCP Server

让旅行助手和财务助手复用一个预算函数。客户端只需要知道如何启动服务，再通过工具清单获取函数的使用说明。

## 1. 运行两个 Agent

在项目根目录执行，无需安装新包、配置 Key 或手动启动服务。

```bash
uv run --locked --offline python examples/07-integration/budget_agents.py
```

[客户端](../../examples/07-integration/budget_agents.py) 创建两个 Deep Agent 实例，各自使用预设的模型请求。两个实例共享一个客户端连接和一个服务进程。工具发现、协议通信、参数校验和计算实际执行。

```text
[stdio →] tools/list
[发现] calculate_budget 按整元汇总旅行费用，计算预算余额或超支金额。
[stdio →] tools/call {'name': 'calculate_budget', 'arguments': {'costs': [100, 400, 200, 100], 'budget': 1000}}
[旅行助手] 合计 800 元，剩余 200 元
[stdio →] tools/call {'name': 'calculate_budget', 'arguments': {'costs': [300, 600, 200], 'budget': 1000}}
[财务助手] 合计 1100 元，超支 100 元
```

注意 tools/list 一次，tools/call 两次。打开 budget_agents.py，把财务助手的 600 改成 400，重新运行应得到“合计 900 元，剩余 100 元”。

## 2. 准备普通函数

打开 [budget.py](../../examples/07-integration/budget.py)。函数接收以元为单位的整数费用列表和总预算，拒绝空列表和负数。

```python
def calculate_budget(costs: list[int], budget: int) -> str:
    """按整元汇总旅行费用，计算预算余额或超支金额。"""
    ...
```

| Python 中的信息 | MCP 工具描述 |
| --- | --- |
| 函数名 | name，客户端按这个名字调用 |
| 文档字符串 | description，帮助模型判断何时使用 |
| 参数名、类型和默认值 | inputSchema，描述字段、类型和必填项 |

## 3. 选择服务端实现

两种写法任选一种，业务函数完全相同。

### A. 默认教学版，直接看协议

[budget_server.py](../../examples/07-integration/budget_server.py) 用 Pydantic 从签名生成 inputSchema。复用 [stdio_rpc.py](../../examples/07-integration/stdio_rpc.py) 读取请求并回写相同 ID 的响应。

```text
客户端                         服务端
initialize                  → 返回版本和工具能力
notifications/initialized   → 初始化完成
tools/list                  → 返回工具名、描述、输入结构
tools/call                  → 检查工具名和参数 → calculate_budget(...)
                            ← content 中返回文本
```

客户端把工具描述包装为 StructuredTool，再传给 create_deep_agent。客户端没有导入 budget.py。教学版仅实现本地示例需要的协议子集。stdio 模式下普通日志写入 stderr，避免污染 stdout 的 JSON-RPC 消息。

### B. FastMCP 版，注册已有函数

[budget_fastmcp.py](../../examples/07-integration/budget_fastmcp.py) 的核心代码如下。

```python
from fastmcp import FastMCP
from budget import calculate_budget

mcp = FastMCP("travel-budget")
mcp.tool(calculate_budget)

if __name__ == "__main__":
    mcp.run(transport="stdio")
```

传入函数对象即可。直接在服务文件中定义函数时，也可以在 def 上方加 @mcp.tool。两种注册方式选一种。FastMCP 负责工具描述、协议处理和调用分发。

已在 7.2 安装可选依赖的环境可以执行以下命令。当前项目缺少 fastmcp，此路径未实测。

```bash
uv run --locked --offline python examples/07-integration/budget_agents.py --fastmcp
```

如需补充依赖，参考 [7.2 第 4 节](02-mcp-client.md)。详见 [FastMCP 工具文档](https://gofastmcp.com/docs/servers/tools)。

## 4. 让其他客户端接入

支持 stdio 的客户端需要一个可执行文件和启动参数。在项目根目录运行下列命令，生成使用本机绝对路径的配置示例。

```bash
.venv/bin/python - <<'PY'
import json, sys
from pathlib import Path
server = Path("examples/07-integration/budget_server.py").resolve()
print(json.dumps({"mcpServers": {"travel-budget": {
    "command": sys.executable, "args": [str(server)]
}}}, indent=2))
PY
```

支持 mcpServers 格式的应用可把 travel-budget 条目合并到已有配置，其他应用按其界面填写 command 和 args。启用后查看工具清单，确认出现 calculate_budget。输入“预算 1000 元，车票 100 元、住宿 400 元，还剩多少？”观察工具回执是否为 500 元。外部客户端兼容性未实测，正式接入建议使用 FastMCP 版并把脚本路径改为 budget_fastmcp.py。

独立应用通过 stdio 通常各自启动一个进程，共用相同代码。若要求多台机器访问同一个常驻服务，可改用带访问控制的 HTTP 部署。

[上一节 7.2](02-mcp-client.md) · [第七阶段目录](README.md) · [下一节 7.4 RAG 基础认知](04-rag-basics.md)
