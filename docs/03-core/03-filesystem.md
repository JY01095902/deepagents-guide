# 3.3 Filesystem 文件系统

用 [filesystem.py](../../examples/03-core/filesystem.py) 创建杭州行程，模拟下雨后修改安排，再读回确认。

## 1. 离线运行

在项目根目录执行，无需密钥。示例预设模型的工具请求，实际执行 Deep Agents 内置的文件操作。

```sh
uv run --locked --offline python examples/03-core/filesystem.py
```

按顺序检查输出。日志在执行完成后统一打印。

| 工具 | 检查结果 |
| --- | --- |
| write_file | 创建 /travel/plan.md，初始安排为西湖散步 |
| ls | /travel 目录下有 plan.md |
| glob | 用 *.md 找到行程文件 |
| grep | 搜索“西湖”命中行程文件 |
| edit_file | 把“西湖散步”替换成“参观博物馆” |
| read_file | 读回的第二行是“上午：参观博物馆” |

## 2. 文件在哪里？

看输出最后一行 `[虚拟文件] ['/travel/plan.md']`。它来自 `result["files"]`。默认 StateBackend 把文件保存在图状态里。这个示例没有配置持久化，重新运行会从空状态开始，Finder 中找不到这个路径。

## 3. 自己修改行程

打开脚本，在 offline_model() 中把 new_string 的值改成“参观美术馆”。保存后重跑第 1 步，检查 read_file 的输出。若替换失败，检查 old_string 是否与初始正文完全匹配。

## 4. 可选：让方舟模型选择工具

沿用 2.2 的 .env，可能产生多次模型调用费用。

```sh
uv run --locked python examples/03-core/filesystem.py --live
```

模型根据 main() 中的需求选择操作，顺序和次数可能变化。用 read_file 的正文和虚拟文件路径核对结果。

[上一节 · 任务规划](02-planning.md) · [第三阶段目录](README.md) · [下一节 · 存储后端](04-backends.md)
