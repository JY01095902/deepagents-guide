# 4.8 综合实践：有记忆的旅行助手

在项目根目录运行 [travel_memory.py](../../examples/04-context/travel_memory.py)。先检查模型输入，再选择是否调用真实模型生成行程。

## 1. 离线验证四种场景

每条命令都是新进程。默认用户为 1001。离线回复固定，重点看 human 和 system 行。

```sh
uv run --locked --offline python examples/04-context/travel_memory.py --thread A --remember "喜欢自然风景，希望避开人群" "安排杭州三日游"
uv run --locked --offline python examples/04-context/travel_memory.py --thread A "第一天去哪？"
uv run --locked --offline python examples/04-context/travel_memory.py --thread B "安排北京三日游"
uv run --locked --offline python examples/04-context/travel_memory.py --user 1002 --thread B "安排北京三日游"
```

| 步骤 | 模型应该收到 | 不应带入 |
| --- | --- | --- |
| 1001 / A 首次 | 旅行偏好、杭州需求 | 其他用户的资料 |
| 1001 / A 续聊 | 旅行偏好、杭州历史、追问 | 北京需求 |
| 1001 / B | 旅行偏好、北京需求 | 杭州历史 |
| 1002 / B | 北京需求 | 1001 的自然风景偏好 |

四次都应看到 [rules.md](../../examples/04-context/memory/rules.md) 中的“每天最多安排两个景点”这一公共约束。它出现在系统消息中。个人偏好则出现在“已保存的旅行偏好”一行。只有 --remember 会主动覆盖该用户的偏好。

## 2. 看三类信息如何汇合

```mermaid
flowchart TD
    A["用户 + 会话 ID"] --> B["恢复当前会话历史"]
    C["用户 ID"] --> D["Store 读取旅行偏好"]
    E["rules.md"] --> F["MemoryMiddleware 加载公共规则"]
    B --> G["本次模型输入"]
    D --> G
    F --> G
    H["本轮问题"] --> G
    G --> I["回答并更新会话"]
```

默认模式在 workspace/04-memory/trip_demo/用户ID 下保存 preference.json 和每个会话的 chat-会话ID.json。跨进程靠程序重载 JSON，只保存消息和偏好，不恢复完整执行检查点。重跑会追加历史。要从头实验，请换一组用户 ID。

## 3. 可选：用方舟生成两份行程

沿用 [2.2 方舟配置](../02-quickstart/02-model.md)。会发送相关历史与偏好并产生费用。真实模型使用独立的 trip_live 目录，首次运行需重新设置偏好。

```sh
uv run --locked python examples/04-context/travel_memory.py --live --thread A --remember "喜欢自然风景，希望避开人群" "安排杭州三日游"
uv run --locked python examples/04-context/travel_memory.py --live --thread B "安排北京三日游"
```

对照两份回答，检查每天是否最多两个景点、是否考虑自然风景，以及北京行程有没有误用杭州的景点。规则和偏好会进入输入，模型仍可能漏掉约束。

## 4. 可选：换成 MongoDB

完成 [4.7 的 MongoDB 配置](07-persistence.md) 后，给第 1 步的每条命令加上 --mongodb。即使使用离线模型，程序仍会连接数据库。此时 MongoDBSaver 自动恢复会话，MongoDBStore 保存偏好。集合名称以 trip_demo 或 trip_live 开头，与 4.7 隔离。不要在同一组测试中切换存储模式。

示例用命令行用户 ID 区分数据，不提供身份认证。请只用测试资料。短对话通常不会触发自动摘要，若要单独观察压缩过程，请运行 [4.3](03-summarization.md) 的实验。

[上一节 · 持久化](07-persistence.md) · [第四阶段目录](README.md) · [下一阶段 · 多智能体协作](../05-agents/README.md)
