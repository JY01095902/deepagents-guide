# 3.1 Tools 工具进阶

把 2.5 的单日天气工具扩展为多日查询。本节直接模拟模型发出的工具请求，不需要密钥，也不会请求方舟。

## 1. 运行四种情况

在项目根目录执行 [weather_tool.py](../../examples/03-core/weather_tool.py)。

```sh
uv run --locked --offline python examples/03-core/weather_tool.py
```

| 输入 | 应看到的状态和结果 | Agent 可以怎么做 |
| --- | --- | --- |
| 上海市，2 天 | success，上海大雨、小雨 | 使用预报安排活动 |
| 上海，7 天 | error，提示 days 的范围 | 告知用户只支持 5 天，不补造剩余预报 |
| 成都，2 天 | success，暂无数据 | 说明缺少资料，不重复相同查询 |
| 模拟超时，2 天 | error，查询超时 | 稍后重试或说明服务暂时不可用 |

“模拟超时”是专门触发异常的测试输入。状态表示工具有没有正常完成，success 也可能没有查到预报。

## 2. 改一次参数

打开脚本底部的测试列表，把 `("上海", 7)` 改为 `("上海", 5)`，保存并重新运行。第二行应从 error 变成 success，返回“大雨、小雨、阴、多云、晴”。

## 3. 对照源码

| 搜索关键词 | 看什么 |
| --- | --- |
| `WeatherQuery` | `Field(ge=1, le=5)` 限定天数，校验器清理城市名的空格和“市”后缀 |
| `@tool(args_schema=WeatherQuery)` | 将参数规则绑定到工具。校验不通过时跳过查询 |
| `handle_validation_error` | 把校验错误转换成可操作的参数提示 |
| `ToolException` | 把已知超时转换成工具错误，保留其他异常供开发者排查 |
| `handle_tool_error = True` | 将 ToolException 的提示返回给调用方，不会自动重试 |

示例向 `invoke()` 传入带 ID 的完整工具调用，得到带 `status` 的 `ToolMessage`。2.5 离线示例只传参数字典，直接得到文本。

[上一节 · 执行过程观测](../02-quickstart/07-observe.md) · [第三阶段目录](README.md) · [下一节 · 任务规划](02-planning.md)
