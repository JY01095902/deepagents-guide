# 8.4.1 在 LangSmith Studio 里调试住宿核算

目标是复现 [8.4 的同一笔房费](04-debugging.md)，在图里找到错误从哪一步开始，再创建修正分支。算式为 460 − 400 = 60 元，教学模型故意发出 640 元的工具请求。

## 1. 先确认入口能运行

[配置文件](../../examples/08-engineering/langgraph.json) 把 hotel_debug 指向 [studio.py](../../examples/08-engineering/travel_app/studio.py) 的 graph。图使用预设模型和本地制度。Studio 开发服务管理自己的线程和检查点，独立运行 debug_trip.py 的历史不会出现在这里。

从项目根目录执行下面的离线自检。它只验证图和工具，无需 Studio。

```bash
PYTHONPATH=examples/08-engineering .venv/bin/python - <<'PY'
from travel_app.studio import graph
out = graph.invoke({"messages": [("user", "杭州房费460元")]})
print(out["messages"][-1].text)
PY
```

应看到房费 640 元、超出 240 元。模型输入金额是故意预设的，换问题也不会自动修复。

## 2. 启动本地开发服务

需要带本地服务支持的 langgraph-cli 和可访问 Studio 的浏览器。已有 CLI 时，在项目根目录执行以下命令。请使用教学数据，浏览器可能要求登录 LangSmith。

```bash
cd examples/08-engineering
PYTHONPATH="$PWD" LANGSMITH_TRACING=false langgraph dev
```

若未配置 CLI，可在上述目录改用以下可选命令。uv 会为该命令准备临时依赖，首次使用可能联网下载。仅做离线练习时直接使用 8.4 的脚本即可。

```bash
PYTHONPATH="$PWD" LANGSMITH_TRACING=false uv run --locked --with 'langgraph-cli[inmem]' langgraph dev
```

保持终端运行，打开启动日志中的 Studio 链接。默认地址为 [Studio 连接本机 2024 端口](https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2024)。若日志端口不同，以日志为准。这里连接的是 LangGraph 开发服务，8.11 的 Nginx 入口不提供 Studio 所需的线程接口。

## 3. 在 Graph 模式提交输入

1. 选择 hotel_debug，点击 New Thread。每次实验都新建线程，避免预设的调用 ID 与之前的回合混合。
2. 在 Input 区域选择 View Raw，粘贴以下 JSON，提交运行。
3. 找到 tools 之前那次 model 的输出，展开 messages，查看最后一条 AIMessage 的 tool_calls。不要选择最后生成总结的 model。

```json
{"messages":[{"role":"user","content":"杭州房费460元"}]}
```

```text
用户消息 460
    ↓
model 的工具参数 640  ← 从这个节点的输出创建分支
    ├─ 原分支      → tools 收到 640 → 超出 240
    ├─ 原样重放    → tools 收到 640 → 超出 240
    └─ 修改后分支  → tools 收到 460 → 超出 60
```

## 4. 先重放，再修改

| 操作 | 在界面上做什么 | 验收 |
| --- | --- | --- |
| Replay | 在发出调用的 model 节点选择 Re-run from here | 再次运行工具，原错误仍能复现 |
| Fork | 回到原分支同一节点，选择 Edit node state，把工具调用里的 args.amount 从 640 改成数字 460，保留消息 ID、调用 ID 和城市，点击 Fork | 新分支的 ToolMessage 中房费为 460，超出 60 |
| 回查 | 切换回原分支，找到对应 tools 输出 | 原来的 240 仍然保留 |

只改最后的回答会绕过核算逻辑。只改用户输入又会触发故意写错的模型。修改工具调用前的参数，才能验证工具在收到正确数据时能否算对。

## 5. 常见问题

- 提示找不到 travel_app，检查当前目录是否为 examples/08-engineering，且 PYTHONPATH 指向该目录。
- 浏览器无法连接，确认终端仍在运行，并检查浏览器访问本地网络的权限。
- 看不到节点编辑操作，先确认已切到 Graph 模式并选中一个已完成运行的节点。
- 结束时在服务终端按 Ctrl+C。命令行等价操作见 [8.4 的 update_state 示例](04-debugging.md)。

参考 [Studio 启动步骤](https://docs.langchain.com/langsmith/quick-start-studio) 和 [线程编辑与分支操作](https://docs.langchain.com/langsmith/use-studio)。

[返回 8.4](04-debugging.md) · [工程化目录](README.md) · [8.5 自动化测试](05-testing.md)
