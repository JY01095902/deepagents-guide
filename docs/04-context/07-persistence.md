# 4.7 记忆持久化

在项目根目录运行 [persistence.py](../../examples/04-context/persistence.py)。每条命令启动一个新进程。模型只打印输入并返回占位回复，不请求方舟。

## 1. 先用现有环境验证重启恢复

```sh
uv run --locked --offline python examples/04-context/persistence.py save
uv run --locked --offline python examples/04-context/persistence.py resume
uv run --locked --offline python examples/04-context/persistence.py new
```

| 操作 | 检查 human 行 |
| --- | --- |
| save | 会话 A 出现杭州三日游和自然风景偏好 |
| resume | 重启后只追问“第一天去哪？”，模型仍看到杭州和偏好 |
| new | 会话 B 看到北京和偏好，没有杭州 |

打开 workspace/04-memory/demo.json 查看 messages 和 travel。脚本手动保存 A 的消息和偏好，启动时按需重新载入。再次 save 会重置示例快照。此模式不保存 B 的历史，也无法恢复执行中断点。

## 2. 用 LangGraph SQLite 扩展自动恢复

可选。本项目未预装该扩展。下面的命令通过 uv 的临时环境加载依赖，首次运行需要网络，不修改项目依赖清单。请按顺序执行。

```sh
uv run --locked --with langgraph-checkpoint-sqlite python examples/04-context/persistence.py save --sqlite
uv run --locked --with langgraph-checkpoint-sqlite python examples/04-context/persistence.py resume --sqlite
uv run --locked --with langgraph-checkpoint-sqlite python examples/04-context/persistence.py new --sqlite
```

首次运行应得到与上表相同的对照结果。重复使用同一 thread_id 会延续已有历史。两种模式的数据彼此独立。

```mermaid
flowchart LR
    A["会话 A"] -->|1001:A| C[("threads.db 中的 A 检查点")]
    B["会话 B"] -->|1001:B| D[("threads.db 中的 B 检查点")]
    S[("preferences.db 中的用户 1001 偏好")] --> M["4.5 的 load_preference"]
    M --> A
    M --> B
```

- SqliteSaver 根据 thread_id 自动保存和恢复图状态。应用只传新消息。
- SqliteStore 按用户命名空间保存偏好。应用仍需显式 put，读取由 4.5 的中间件完成。
- 两个数据库都在 workspace/04-memory 下。新进程必须指向相同的文件。目录已加入 Git 忽略规则，演示数据未加密。

## 3. 用 MongoDB 同时保存会话和用户偏好

使用单独的练习数据库。以下操作需要已有的 MongoDB 实例和可读写、创建索引的账号。模型仍然离线，执行命令时会实际读写数据库。

### 3.1 准备可选依赖

仅在选择 MongoDB 时手动执行一次。此命令会修改项目依赖和锁文件。

```sh
uv add "langgraph-checkpoint-mongodb>=0.5.0" "langgraph-store-mongodb>=0.3.0" pymongo
```

### 3.2 在项目根目录的 .env 中添加配置

```dotenv
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB=deepagents_demo
```

本地地址仅适用于已启动且无需认证的本机实例。使用 Atlas 时替换为自己的连接字符串。不要提交密钥。终端已有的同名环境变量优先。三个命令应使用同一个数据库。

### 3.3 分别启动三个进程

```sh
uv run --locked python examples/04-context/persistence.py save --mongodb
uv run --locked python examples/04-context/persistence.py resume --mongodb
uv run --locked python examples/04-context/persistence.py new --mongodb
```

- save：写入用户 1001 的旅行偏好，向会话 1001:A 发送杭州旅行需求。
- resume：检查 human 行中是否同时出现杭州、偏好和“第一天去哪？”。
- new：会话 1001:B 应出现偏好和北京需求，不应继承 A 的杭州记录。

new 使用固定的 B，重复运行会继续 B。save 会更新同一个偏好键并继续 A。三种后端的数据互相独立。

### 3.4 在 MongoDB Compass 中检查

连接同一实例，刷新 deepagents_demo 数据库。也可以用 MONGODB_DB 指定其他名称。

| 集合 | 负责组件 | 检查内容 |
| --- | --- | --- |
| checkpoints | MongoDBSaver | 用过滤器 `{"thread_id":"1001:A"}` 查看 A 的检查点 |
| checkpoint_writes | MongoDBSaver | 执行步骤中的中间写入 |
| memories | MongoDBStore | 用户偏好，命名空间为 users / 1001 / preferences，键为 travel |

如果连接超时，检查实例地址、服务状态和网络访问权限。提示先执行 save 时，确认三次运行的数据库名和实例一致。

参考 [MongoDB 与 LangGraph 集成](https://www.mongodb.com/docs/atlas/ai-integrations/langgraph/)。

[上一节 · MemoryMiddleware](06-memory.md) · [第四阶段目录](README.md) · [下一节 · 综合实践](08-travel-memory.md)
