# 5.2 Subagents 子智能体

让主助手回答“上海明天适合散步吗？请给一个室内备选景点。” 打开 [subagents_demo.py](../../examples/05-agents/subagents_demo.py)，从项目根目录运行。

## 1. 离线观察两次委派

```sh
uv run --locked --offline python examples/05-agents/subagents_demo.py
```

模型的委派顺序和回答已预设。框架实际运行两个子智能体及其本地工具。前半段是各助手收到的消息，后半段是从主助手历史中提取的委派记录，属于同一次执行。

```mermaid
flowchart TD
    M["主助手"] -->|task| W["weather 天气助手"]
    M -->|task| A["attractions 景点助手"]
    W --> T["get_weather"]
    A --> P["get_attractions"]
    W -->|大雨，不宜散步| R["主助手汇总"]
    A -->|上海博物馆| R
```

检查每条 [委派] 和 [返回] 的 ID 是否匹配。离线示例用角色名作为 ID，真实模型可能生成完全不同的 ID。

## 2. 在 build_team() 中对照角色定义

| 字段 | 作用 | 天气助手示例 |
| --- | --- | --- |
| name | 委派目标的唯一名称 | weather |
| description | 帮主助手判断何时选择它 | 评估户外活动风险 |
| system_prompt | 指导子助手怎样完成任务 | 返回天气和散步建议 |
| tools | 分配给该角色的业务工具 | get_weather |
| model | 执行该角色的模型 | 在线时复用方舟模型 |

找到 `subagents=[weather, attractions]`。这是注册入口。两个角色可以共用一个模型，各自维护本次任务的消息。主助手无需单独注册 task 工具。

## 3. 可选：让方舟自主选择

沿用 [2.2 的 .env](../02-quickstart/02-model.md)。真实调用可能产生多次模型费用，天气和景点仍为模拟数据。

```sh
uv run --locked python examples/05-agents/subagents_demo.py --live
```

查看 [委派] 中的 subagent_type 和 description。前者是选中的角色，后者是本次具体任务。如果只有最终回答，说明主助手没有发出可识别的 task 请求。

## 4. 改一个问题再试

在带 --live 的命令后加上 `--question "上海明天有雨吗？"`。对比景点助手是否仍被调用。离线模式预设了委派，因此不适合测试模型选择。

[上一节 · 多智能体架构](01-architecture.md) · [第五阶段目录](README.md) · [下一节 · 任务委派](03-task.md)
