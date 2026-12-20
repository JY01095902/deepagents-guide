# 3.4 Backends 存储后端

在项目根目录运行 [backends.py](../../examples/03-core/backends.py)。每条命令启动一个新进程。示例预设工具请求，实际执行读写，不调用方舟。

## 1. 用 StateBackend 写入，再启动新进程读取

```sh
uv run --locked --offline python examples/03-core/backends.py state write
uv run --locked --offline python examples/03-core/backends.py state read
```

第一条写入后立即读回“上午：参观博物馆”。第二条显示 File not found 是预期结果。本例没有保存和恢复上次的图状态。

## 2. 换成 FilesystemBackend

```sh
uv run --locked --offline python examples/03-core/backends.py disk write
uv run --locked --offline python examples/03-core/backends.py disk read
```

两次都能读到行程。文件已存在时，第一条会跳过写入并保留你的修改。

## 3. 验证读到的确实是本地文件

打开项目下的 [travel/plan.md](../../workspace/03-backends/travel/plan.md)，把“博物馆”改成“美术馆”，保存后只运行第二条 disk read。终端应显示“上午：参观美术馆”。

## 4. 对照配置

```python
backend = FilesystemBackend(root_dir=ROOT, virtual_mode=True)
agent = create_deep_agent(model=model, backend=backend)
```

本例 ROOT 指向项目下的 workspace/03-backends。工具使用的 /travel/plan.md 会映射到该目录下的 travel/plan.md。虚拟路径不提供进程隔离。保存文件也不会自动保存对话历史。

| 需要 | 选用 |
| --- | --- |
| 文件跟随图状态 | StateBackend |
| 编辑器可以直接打开的文件 | FilesystemBackend |
| 跨会话共享文件 | StoreBackend，跨进程保留需配置持久化 Store |
| 临时资料和长期文件分开存放 | CompositeBackend，按路径前缀分配后端 |

## 沿源码看同一个路径写到了哪里

```text
write_file("/travel/plan.md", ...)
  ├─ StateBackend.write → _send_files_update → 图状态 files
  │    └─ 要跨进程恢复，需要持久化检查点并使用相同会话
  └─ FilesystemBackend → 映射到配置的本地根目录
       └─ 新进程指向相同目录即可读取
```

在 deepagents/backends/state.py:206 查看 write，跟到第 99 行 _send_files_update。当前版本把文件更新排入图的写入队列。工具回执里显示的路径是后端路径。要判断数据能保留多久，继续检查后端实例、检查点和磁盘卷的生命周期。容器内写磁盘时还要确认目录是否挂载持久卷。

[上一节 · 文件系统](03-filesystem.md) · [第三阶段目录](README.md) · [下一节 · 综合实践](05-travel.md)
