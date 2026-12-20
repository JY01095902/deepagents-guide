# 4.1 Context 上下文

**上下文（Context）是模型在这一次推理时实际收到的信息。** 以“明天去上海要带伞吗？”为例，先看输入来自哪里，再运行示例，观察天气预报何时进入上下文。

```mermaid
flowchart LR
    A["系统指令"] --> G["本次上下文"]
    B["用户问题"] --> G
    C["历史消息"] --> G
    D["工具定义"] --> G
    E["工具结果"] --> G
    F["按需加载的记忆和资料"] --> G
    G --> H["模型推理"]
    H --> I["回答或工具请求"]
```

**工具定义**告诉模型可以查天气。**工具结果**才告诉模型上海明天是否有雨。

## 1. 在项目根目录运行

```sh
uv run --locked --offline python examples/04-context/context.py
```

[示例代码](../../examples/04-context/context.py) 预设两次模型回复，真实执行本地天气工具。无需密钥，不调用方舟。打印位置是离线模型入口，不是服务商的 HTTP 请求。

## 2. 对照两次模型调用

```mermaid
flowchart TD
    subgraph first["第一次上下文"]
        A["系统指令：你是旅行助手<br/>用户：明天去上海要带伞吗？<br/>工具定义：包含 get_weather"]
    end
    A --> B["模型请求 get_weather，城市为上海"]
    B --> C["程序执行天气工具"]
    subgraph second["第二次上下文"]
        D["保留原有系统指令、用户问题和工具定义"]
        D --> E["新增 AIMessage：查询上海天气"]
        E --> F["新增 ToolMessage：上海明天有雨（模拟）"]
    end
    C --> D
    F --> G["模型回答：建议带伞"]
```

对照终端输出，注意第二次调用的输入还没有最终回答。

| 查看位置 | 消息顺序 | 重点 |
| --- | --- | --- |
| 第一次模型调用 | system → human | 有天气工具的说明，还没有上海天气 |
| 第二次模型调用 | system → human → ai → tool | 新增模型的查询请求和实际返回的模拟预报 |
| 最终 State.messages | human → ai → tool → ai | 最后一条是回答，系统指令在调用时单独加入 |

两次调用都能看到工具列表。检查 get_weather 在第一次调用前是否已可用，以及“上海明天有雨”何时首次出现。

## 3. 查看工具定义

```sh
uv run --locked --offline python examples/04-context/context.py --full
```

找到“天气工具定义”，查看 description 和 parameters。工具定义描述用途和参数，预报数据由工具执行后返回。

## 4. 对照源码

在本地 .venv/lib/python3.12/site-packages/langchain/agents/factory.py 搜索 `def _execute_model_sync`。依次查看 `_get_bound_model(request)`、`request.system_message` 和 `model_.invoke(messages)`。框架先绑定工具，再组合消息并调用模型。

下面是上述源码的简化版。工具绑定在模型上，系统消息在调用前加入。

```python
model, _ = _get_bound_model(request)
messages = request.messages
if request.system_message:
    messages = [request.system_message, *messages]
output = model.invoke(messages)
```

这解释了示例里的一个细节：两次模型调用都有 system，但最终的 `State.messages` 里没有这条消息。

## 5. State 和 Context 有什么区别？

**State 记录 Agent 维护的数据，Context 取决于这次调用选用了哪些信息。**

```mermaid
flowchart LR
    A[("Agent State")] -->|"选取消息和任务信息"| B["组装上下文"]
    C[("文件存储 Backend")] -->|"读取相关段落"| B
    D[("长期记忆 Memory")] -->|"加载相关偏好"| B
    E["系统指令和工具定义"] --> B
    B --> F["本次 Context"]
    F --> G["模型推理"]
```

| 已有数据 | 模型怎样才能看到 |
| --- | --- |
| 历史对话 `messages` | 框架选取并传入消息，较早的对话可能已被摘要替代 |
| 任务清单 `todos` | 通过工具返回的清单或中间件加入的进度信息 |
| 行程文件 `/travel_plan.md` | 例如调用 `read_file`，将读到的正文作为工具结果传回 |
| 用户偏好 `user_preferences` | 从状态或存储中取出相关偏好，加入模型输入 |

例如，3.5 生成的旅行报告即使还在磁盘上，新会话也不会自动获得全文。若要让模型修改第三天的安排，可以先读取第三天的行程，再把相关段落和修改要求一起交给模型。

## 6. 为什么需要管理上下文？

如果每轮都重复传入完整报告，输入会占用更多 Token，可能增加费用和等待时间，还可能挤掉重要的用户要求。下一节 **4.2 上下文工程** 将练习如何筛选本次任务需要的信息。

[第四阶段目录](README.md) · [下一节 · 上下文工程](02-engineering.md)
