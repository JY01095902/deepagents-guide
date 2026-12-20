# 2.4 System Prompt

让出行助手在有预报时按两行回答，缺少预报时先追问。沿用 2.3 的环境，在项目根目录执行。每次运行会请求方舟模型，可能产生费用，无需开通联网搜索。

## 1. 用同一个问题做对比

先运行 2.3 的示例，观察回答格式。

```sh
uv run --locked python examples/02-quickstart/first_agent.py "模拟预报：上海明天有大雨。出门要注意什么？"
```

再运行加了系统提示词的示例，默认问题与上面完全相同。

```sh
uv run --locked python examples/02-quickstart/system_prompt.py
```

检查第二次回答有没有按两行输出，例如：

```text
天气：上海明天有大雨。
建议：出门记得带伞。
```

## 2. 试试不提供天气

```sh
uv run --locked python examples/02-quickstart/system_prompt.py "明天去上海需要带伞吗？"
```

预期只回复“请先提供天气预报。”。模型可能偏离格式，提示词不能保证每次逐字一致。

## 3. 自己改一条规则

打开 [system_prompt.py](../../examples/02-quickstart/system_prompt.py)，找到传给 `create_deep_agent` 的 `SYSTEM_PROMPT`。把最后一行的“建议：给出一条具体的出行建议”改为“装备：只写一件要带的物品”，保留末尾的三引号。

保存后重新执行第 1 步的第二条命令。检查第二行是否变成“装备：雨伞”。

- `system_prompt` 放每次任务都要遵守的规则。
- `question` 放本次要处理的预报或问题。

如果修改后没有变化，先确认文件已保存，运行的是 `system_prompt.py`。如果业务要求严格两行，还应在程序中校验输出。

[上一节 · 创建第一个 Agent](03-first-agent.md) · [快速入门目录](README.md) · [下一节 · 自定义工具](05-custom-tools.md)
