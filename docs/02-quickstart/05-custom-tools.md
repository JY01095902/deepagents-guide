# 2.5 自定义工具

在项目根目录运行 [custom_tools.py](../../examples/02-quickstart/custom_tools.py)。天气来自本地模拟数据，无需开通联网搜索。第 1 步离线运行，第 2、3 步使用 2.2 的方舟配置，可能产生模型费用。

## 1. 单独测试工具

```sh
uv run --locked python examples/02-quickstart/custom_tools.py --offline 上海
```

应看到两行。此时由程序直接传入城市，模型没有参与。

```text
[调用] get_weather(city='上海')
[返回] 上海明天的模拟预报：大雨，18°C
```

## 2. 让 Agent 自己选择工具

```sh
uv run --locked python examples/02-quickstart/custom_tools.py "明天去上海需要带伞吗？"
```

系统提示词没有指定工具或调用次数。模型根据问题和工具描述自行决定。若调用了工具，会先看到调用和返回记录，然后看到类似下面的回答。

```text
[回答] 根据模拟预报，上海明天有大雨，建议带伞。
```

如果只有回答，没有 `[调用]` 日志，说明本次没有执行本地天气工具。可换成“雨天出行一般要注意什么？”再运行一次，对比日志。

## 3. 测试两个城市

```sh
uv run --locked python examples/02-quickstart/custom_tools.py "明天北京和上海哪里更适合散步？"
```

观察模型查询了哪些城市、各查询几次。如果查到了北京晴、上海大雨，看看回答是否结合了两条预报。

## 4. 动手增加一个城市

打开 [custom_tools.py](../../examples/02-quickstart/custom_tools.py)，把文件顶部的 `FORECASTS` 替换为：

```python
FORECASTS = {"上海": "大雨，18°C", "北京": "晴，26°C", "成都": "阴，22°C"}
```

保存后执行下面的命令，确认成都从“暂无数据”变成“阴，22°C”。

```sh
uv run --locked python examples/02-quickstart/custom_tools.py --offline 成都
```

## 排查问题

- 仍然提示先提供天气预报：检查运行的文件是否为 `custom_tools.py`。本节已替换 2.4 的追问规则。
- 离线成功，在线没有调用记录：确认问题包含城市和“明天”，并检查注册时写的是 `tools=[get_weather]`。
- 在线报工具参数相关的 400：保留错误字段名，核对方舟模型对自定义函数调用的支持。无需为本例开通联网搜索。

[上一节 · System Prompt](04-system-prompt.md) · [快速入门目录](README.md) · [下一节 · 调用与流式输出](06-streaming.md)
