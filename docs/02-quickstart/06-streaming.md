# 2.6 调用与流式输出

在项目根目录运行 [streaming.py](../../examples/02-quickstart/streaming.py)。沿用 2.5 的天气助手和方舟配置。每条命令都会单独请求模型，可能产生费用。

## 先跑离线对照实验

在项目根目录执行 [compare_calls.py](../../examples/02-quickstart/compare_calls.py)，无需密钥，不调用模型。

```sh
uv run --locked --offline python examples/02-quickstart/compare_calls.py
```

观察两件事：第一段文字何时出现？“后台任务更新”出现在“回答结束”之前还是之后？

| 方法 | 首次看到文字 | 后台任务何时更新 |
| --- | --- | --- |
| invoke | 1.2 秒，完整回答 | 回答结束之后 |
| ainvoke | 1.2 秒，完整回答 | 等待期间 |
| stream | 0.4 秒，第一块 | 回答结束之后 |
| astream | 0.4 秒，第一块 | 等待期间 |

实验用 LangChain Runnable 模拟三块文本，每块固定等待 0.4 秒。计时仅用于演示。同步调用直接在事件循环线程执行，因此会阻塞同一循环的后台任务。异步等待时可以让其他任务运行。下面的示例再换成真实模型。

## 1. 等完整回答

```sh
uv run --locked python examples/02-quickstart/streaming.py invoke
```

默认问题是“上海雨天步行出门要做哪些准备？请分五点说明。” 等 Agent 执行完，程序一次打印最后一条消息。

## 2. 边生成边显示

```sh
uv run --locked python examples/02-quickstart/streaming.py stream
```

问题相同。观察第一行出现后，后面的文字是否陆续显示。两次独立生成的内容可能不同。

## 3. 换成天气查询

```sh
uv run --locked python examples/02-quickstart/streaming.py stream "明天上海需要带伞吗？"
```

如果模型选择查询模拟预报，会看到工具打印的 `[调用]` 和 `[返回]`。这两行在两种模式中都可能出现。判断是否流式输出时要观察模型回答的文字。

## 4. 查看每次收到的文本块

打开 [streaming.py](../../examples/02-quickstart/streaming.py)，将循环内的打印语句临时改成下面这行，保留原缩进。

```python
print(repr(chunk.text), flush=True)
```

重新执行第 2 步。每行代表一块文本，可能包含一个字、几个词或更长的内容。观察后改回 `print(chunk.text, end="", flush=True)` 即可连续显示。

## 5. 让工具在返回前上报进度

运行 [tool_stream.py](../../examples/02-quickstart/tool_stream.py)。这会请求方舟模型，天气仍使用本地模拟数据。

```sh
uv run --locked python examples/02-quickstart/tool_stream.py
```

模型选择天气工具时，应先看到两条 `[进度]`，然后是 `[工具结果]` 和模型回答。模拟查询很快，几行可能同时出现在屏幕上。

工具内部通过 `get_stream_writer()` 取得发送函数，每次 `writer(...)` 发送一条进度。外层循环用 `custom` 接收进度、`updates` 读取工具返回值、`messages` 展示模型文本。进度不会自动写进模型的消息历史。

## 6. 异步调用 ainvoke 和 astream

在根目录运行 [async_streaming.py](../../examples/02-quickstart/async_streaming.py)。两条命令各自请求方舟模型，可能产生费用。

### ainvoke：等待完整结果

```sh
uv run --locked python examples/02-quickstart/async_streaming.py ainvoke
```

程序用 `await agent.ainvoke(inputs)` 等待结果，完成后一次打印回答。

### astream：逐块接收文本

```sh
uv run --locked python examples/02-quickstart/async_streaming.py astream
```

程序用 `async for` 逐块读取 `agent.astream(...)`。两种模式都可以在命令末尾追加带引号的问题，例如 `"明天上海需要带伞吗？"`。

## 常见问题

| 现象 | 怎么检查 |
| --- | --- |
| 文字一下子全出现 | 按第 4 步看分块。如果只有一块，终端无法再提前展示其中的文字 |
| 工具执行期间没有文字 | 示例只打印模型文本，工具参数片段会被跳过。等待工具返回 |
| 只有 stream 报错 | 用第 1 步对照，检查方舟返回的流式请求错误信息 |

[上一节 · 自定义工具](05-custom-tools.md) · [快速入门目录](README.md) · [下一节 · 执行过程观测](07-observe.md)
