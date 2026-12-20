# 2.3 创建第一个 Agent

运行 [first_agent.py](../../examples/02-quickstart/first_agent.py)，让 Agent 根据你提供的模拟预报给出行建议。沿用 [2.2 的 .env](02-model.md)，无需开通联网搜索。每次运行都会调用方舟模型，可能产生费用。

## 1. 运行示例

在终端执行：

```sh
cd ~/Developer/projects/personal/deepagents-demo
uv run --locked python examples/02-quickstart/first_agent.py
```

默认输入是“根据这条模拟预报给一句出行建议：上海明天有大雨。”

看到类似“建议带伞，尽量避开积水路段”的回答即可。措辞可能不同。

## 2. 换一条预报再运行

```sh
uv run --locked python examples/02-quickstart/first_agent.py "模拟预报：北京明天晴，紫外线强。给我一句出行建议。"
```

回答应随输入变化，例如建议防晒。每次运行都是新对话。

## 3. 对照代码看执行过程

打开 [first_agent.py](../../examples/02-quickstart/first_agent.py)，找到这三行。无需单独执行。

```python
agent = create_deep_agent(model=build_model())
result = agent.invoke({"messages": [{"role": "user", "content": question}]})
print(result["messages"][-1].text)
```

1. 用已配置的方舟模型创建 Agent。
2. 把问题放进用户消息，调用 `invoke()` 启动执行循环。
3. 取返回状态中最后一条消息的文本并打印。

## 常见问题

| 现象 | 操作 |
| --- | --- |
| 找不到脚本 | 回到项目根目录，重新执行第 1 步 |
| 提示缺少 ARK 变量 | 按 [2.2](02-model.md) 检查项目根目录的 .env |
| 回答无法查询实时天气 | 在问题中写出模拟预报。查询工具将在 2.5 添加 |

[上一节 · 模型接入](02-model.md) · [快速入门目录](README.md) · [下一节 · System Prompt](04-system-prompt.md)
