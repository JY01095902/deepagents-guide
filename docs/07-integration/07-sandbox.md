# 7.7 Sandbox 沙箱

给旅行助手一组费用，让它写 Python 脚本，执行 Shell 命令，生成 CSV 并读回检查。模型的工具请求由 [sandbox_trip.py](../../examples/07-integration/sandbox_trip.py) 预设，无需 API Key。容器由项目自定义的 [DockerSandbox](../../examples/07-integration/docker_backend.py) 管理。

## 1. 先预览，再运行

从项目根目录预览五步操作和 Python 源码。此命令不启动 Docker。

```bash
.venv/bin/python examples/07-integration/sandbox_trip.py --preview
```

检查 Docker 服务和镜像。

```bash
docker info
docker image inspect python:3.12-slim
```

如果服务未运行，先启动 Docker Desktop。若提示 No such image，下面的命令会联网下载镜像，按需手动执行。

```bash
docker pull python:3.12-slim
```

镜像就绪后运行。脚本使用 --pull=never，缺镜像不会下载，也不会回退到本机 Shell。

```bash
uv run --locked --offline python examples/07-integration/sandbox_trip.py
```

预期看到三次 execute 的退出码为 0，read_file 显示 6 行，最后一行是“合计,800”。脚本把通过检查的 CSV 导出到 workspace/07-sandbox/ 下的独立目录，终端会显示完整路径。

## 2. 对照工具调用看文件在哪里

```text
宿主机                                  一次性 Docker 容器
Deep Agent → FilesystemMiddleware
                 ↓
            DockerSandbox ───────────→ /work/report.py
                 │                     python3 /work/report.py
                 │                            ↓
                 │                     /work/report.csv
应用导出文件 ← download_files ────────────────┘
```

| 顺序 | 工具 | 参数或命令 | 观察点 |
| --- | --- | --- | --- |
| 1 | write_file | /work/report.py | 写入报表脚本 |
| 2 | execute | pwd && ls -l /work | 确认工作目录和脚本 |
| 3 | execute | python3 /work/report.py | Python 计算 100 + 400 + 200 + 100 |
| 4 | execute | wc -l /work/report.csv | 表头、4 条明细和合计，共 6 行 |
| 5 | read_file | /work/report.csv | CSV 原文进入 ToolMessage |

五步使用同一个容器。每次 execute 都启动新的 Shell，所以文件保留，上一次执行的 cd 和临时变量不会自动延续。

## 3. Deep Agents 如何接入沙箱

```python
with sandbox() as backend:
    agent = create_deep_agent(model=model, backend=backend)
    result = agent.invoke({"messages": [("user", "生成并核对差旅费用 CSV。")]})
    report = backend.download_files(["/work/report.csv"])[0]
```

上面展示接线方式。完整脚本通过 run_agent 构造离线模型。框架提供 write_file、read_file 和 execute，应用负责创建、导出和清理容器。Python 通过 execute 启动容器里的解释器。

本地源码 .venv/lib/python3.12/site-packages/deepagents/backends/sandbox.py 中的 BaseSandbox 提供文件操作的通用实现。自定义后端实现以下四个接口。

| 接口 | 本例如何实现 |
| --- | --- |
| id | 返回本次容器名称 |
| execute | docker exec 在容器中运行 sh -c，返回输出和退出码 |
| upload_files | 通过标准输入把字节传给容器内的 Python |
| download_files | 从容器指定路径读取字节 |

## 4. 隔离范围和限制

- 容器禁用外部网络，根文件系统只读，使用非 root 用户，删除 Linux capabilities，限制 CPU、内存和进程数。工作目录和临时目录使用 tmpfs。
- 不挂载项目目录、.env 或 Docker 套接字。只有宿主应用调用 Docker。容器退出后临时文件消失，需提前导出。
- 单条命令客户端等待上限 10 秒。超时会退出本次任务并尝试清理容器。容器主进程最多运行约 300 秒。命令非零退出时检查 artifact 中的 exit_code。
- 本例面向固定、可审阅的小脚本。收集输出后才截断，不能防止大量输出占用宿主内存。生产环境执行未知代码还需更强隔离、流量限制和产物审查。
- 本机没有目标镜像，容器路径未实测。工具顺序、文件读写和 CSV 计算已通过临时目录替代执行层验证。

参考 [Docker run 参数](https://docs.docker.com/reference/cli/docker/container/run/) 和 [Docker none 网络](https://docs.docker.com/engine/network/drivers/none/)。

## 5. 什么时候启动沙箱？

| 方式 | 触发时机 | 取舍 |
| --- | --- | --- |
| 提前启动 | 进入 sandbox() 时创建，随后创建 Agent | 流程简单。即使没有命令也占用容器 |
| 按需启动 | 首次需要执行命令或读写沙箱文件时 | 普通问答无需容器，首次使用需要等待启动 |
| 沙箱池 | 服务预先准备若干空闲实例，收到任务后分配 | 减少启动等待，但要维护容量和租户隔离，归还时销毁或彻底重置 |

7.7 的 sandbox_trip.py 提前启动容器。7.8 在查询与核验通过后才启动。延迟初始化通用 Backend 时，execute、上传、下载等入口都要确保实例已启动，并对并发首次访问加锁。

## 6. 沙箱属于用户、会话还是任务？

启动时机和复用范围可独立选择。应用管理映射，Deep Agents 不会自动按 user_id 或 thread_id 分配容器。

| 复用范围 | 服务端映射键示例 | 文件可见范围 |
| --- | --- | --- |
| 用户级 | user_id | 同一用户不同会话共享，适合个人工作区 |
| 会话级 | (user_id, thread_id) | 同一对话可以继续编辑上轮报表 |
| 任务级 | (user_id, thread_id, task_id) | 每次任务独立，结束即清理。7.7 和 7.8 采用此方式 |

会话级按需启动示例（空闲 10 分钟回收是示例策略）：

```text
用户 1001
├─ 会话 A  查天气 → 不启动
│          生成报表 → 启动 S1 → 修改报表复用 S1 → 空闲超时后销毁
└─ 会话 B  生成另一份报表 → 启动 S2
用户 1002
└─ 会话 A  生成报表 → 启动 S3，与用户 1001 隔离
```

用已认证身份校验会话归属，不能仅凭请求提供的 thread_id 就连接沙箱。多租户环境还应在映射键中加入租户标识。

## 7. 恢复会话时，文件还在吗？

Store 可保存长期偏好，Checkpointer 保存图状态和进度，沙箱持有临时文件与运行环境。恢复检查点不会复活被销毁的容器。需要跨轮修改时，先将报表导出到有访问控制的持久化存储，记录文件标识。恢复时检查沙箱是否存活，必要时新建并重新上传文件。

[上一节 7.6](06-agentic-rag.md) · [第七阶段目录](README.md) · [下一节 7.8 综合实践](08-trip.md)
