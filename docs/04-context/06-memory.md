# 4.6 MemoryMiddleware 自动加载记忆文件

目标是让旅行助手在收到“帮我安排北京三日游”时，同时看到已有的旅行偏好。

## 1. 运行对照实验

在项目根目录执行 [memory_demo.py](../../examples/04-context/memory_demo.py)。无需密钥。脚本创建两个独立的 Agent，读取同一目录，打印离线模型实际收到的系统消息中的记忆片段。

```sh
uv run --locked --offline python examples/04-context/memory_demo.py
```

| 配置 | 系统消息中的记忆 | 用户消息 |
| --- | --- | --- |
| memory=None | 无 | 帮我安排北京三日游。 |
| memory=["/travel.md"] | 喜欢自然风景、避开人群、每天最多两个景点 | 帮我安排北京三日游。 |

这里检查的是模型输入。回复由离线模型预设，无法验证真实模型是否遵循了偏好。

## 2. 修改偏好并验证

打开 [travel.md](../../examples/04-context/memory/travel.md)，把“两个景点”改为“一个景点”。保存后重新运行第 1 步，确认只有第二组出现新偏好。

## 3. 对照配置

```python
backend = FilesystemBackend(root_dir=ROOT, virtual_mode=True)
agent = create_deep_agent(model=model, backend=backend, memory=["/travel.md"])
```

ROOT 指向 examples/04-context/memory。虚拟路径 /travel.md 对应该目录下的 travel.md。配置 memory 后框架注册 MemoryMiddleware，无需再手动添加。

```mermaid
flowchart TD
    A["before_agent"] --> B{"状态已有 memory_contents？"}
    B -->|否| C["从 Backend 读取指定文件"]
    C --> D["写入 memory_contents"]
    B -->|是| E["复用已加载的内容"]
    D --> F["组装系统消息中的 agent_memory"]
    E --> F
    F --> G["模型收到系统消息和用户问题"]
```

## 4. 排查问题

- 找不到偏好：检查 root_dir 和文件名。当前版本会跳过不存在的文件。
- 编辑后仍显示旧内容：如果使用 Checkpointer，旧会话可能已有 memory_contents。换一个新的 thread_id 验证。此示例每次重跑都使用新状态。
- 用户刚说的偏好没有保存：自动加载已有文件不保证自动写回。需要明确的保存逻辑或实际执行文件编辑工具。
- 多用户共用目录：同一路径会读到同一份文件。为每位用户配置独立的存储范围，避免混用个人偏好。

4.5 的 Store 按 namespace 和 key 管理数据。本节的 MemoryMiddleware 按路径加载文件。两者可通过 StoreBackend 配合，但不会自动将任意 Store 键值转换为记忆文件。

## 5. 源码中何时加载，何时注入

在 deepagents/middleware/memory.py 分别定位 before_agent（297）和 wrap_model_call（403）。前者检查已有 memory_contents，按配置从后端加载并返回状态更新。后者在模型请求发送前使用已加载的内容组装系统消息。异步路径分别看 abefore_agent 和 awrap_model_call。

当你在同一条会话中修改文件后追问，先检查当前状态中的 memory_contents，再检查模型实际收到的系统消息。磁盘内容、图状态和模型输入可能处于不同版本。

[上一节 · Store](05-store.md) · [第四阶段目录](README.md) · [下一节 · 记忆持久化](07-persistence.md)
