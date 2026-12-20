# 2.1 环境搭建

在 macOS 终端按顺序操作。最后看到 `环境就绪`，就可以进入 [2.2 模型接入](02-model.md)。

## 1. 检查 uv

```sh
uv --version
```

看到版本号就跳到第 2 步。如果提示 `command not found: uv`，用 Homebrew 安装。

```sh
brew install uv
uv --version
```

## 2. 进入项目并同步依赖

如果项目放在其他目录，先替换第一行路径。这个项目已有依赖清单和锁文件，直接同步即可。

```sh
cd ~/Developer/projects/personal/deepagents-demo &&
uv python install 3.12 &&
uv sync --locked
```

## 3. 验证环境

在同一个终端执行。

```sh
uv run --locked python -V
uv run --locked python -c 'from deepagents import create_deep_agent; import langchain_openai, dotenv; print("环境就绪")'
```

预期输出（补丁版本可能不同）：

```text
Python 3.12.x
环境就绪
```

## 常见问题

| 现象 | 操作 |
| --- | --- |
| 找不到 brew | 按 [Homebrew 官网](https://brew.sh/) 安装并完成终端配置，再执行第 1 步 |
| 找不到 pyproject.toml | 执行 `pwd` 和 `ls`，切换到包含 `pyproject.toml` 和 `uv.lock` 的项目目录 |
| 模块导入失败 | 重新执行第 2 步，确认没有报错，再用第 3 步的 `uv run` 命令验证 |

<details>
<summary>仅供从零新建项目时参考（当前仓库跳过）</summary>

在新的空目录中执行以下命令，然后按第 3 步验证。

```sh
uv init --bare --python 3.12
uv python pin 3.12
uv add deepagents langchain-openai python-dotenv
```

将以下内容加入新项目的 `.gitignore`，保留 `pyproject.toml`、`.python-version` 和 `uv.lock` 供其他人复现环境。

```gitignore
.venv/
.env
__pycache__/
*.pyc
.DS_Store
```

</details>

[快速入门目录](README.md) · [下一节 · 模型接入](02-model.md)
