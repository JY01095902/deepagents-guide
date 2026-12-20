# 5.6 Skills 技能系统

**按需加载指技能正文进入模型上下文的时机。** 本例先把两份文件放进 StateBackend。框架发现技能时会从后端批量取回文件并解析元数据，普通模式下只将技能目录加入系统消息。模型需要细节时再调用 read_file。

## 1. 对比三种请求

在项目根目录运行 [skills_demo.py](../../examples/05-agents/skills_demo.py)。无需密钥。离线模型预设工具请求，框架实际扫描目录、组装提示词、读取文件。

```sh
uv run --locked --offline python examples/05-agents/skills_demo.py budget
uv run --locked --offline python examples/05-agents/skills_demo.py route
uv run --locked --offline python examples/05-agents/skills_demo.py chat
```

先看 [后端批量读取]，再看 [系统消息中的技能目录] 和 [上下文含正文特征句]。

| 参数 | 第一次模型输入 | 读文件后的模型输入 |
| --- | --- | --- |
| budget | 两项正文均为 False | 只有预算为 True |
| route | 两项正文均为 False | 只有行程为 True |
| chat | 两项正文均为 False | 未请求文件，无第二次调用 |

探针检查两句只写在正文里的文字：“预留 10% 机动金”和“预留 30 分钟转场”。如果修改这两句，也要同步修改脚本的检查字符串。

## 2. 打开技能文件

- [预算技能](../../examples/05-agents/skills/trip-budget/SKILL.md)
- [行程技能](../../examples/05-agents/skills/day-plan/SKILL.md)

顶部两条三横线之间是 YAML 元数据。name 与目录名保持一致，description 写清适用场景。横线下方的 Markdown 正文包含具体步骤。把预算技能的 description 补充为“也适用于差旅报销试算”，重跑 chat，检查第一轮目录的变化。

## 3. 追踪一次调用

```mermaid
sequenceDiagram
    participant S as SkillsMiddleware
    participant B as Backend
    participant M as 主模型
    participant F as 文件工具
    S->>B: 扫描技能目录，批量获取 SKILL.md
    B-->>S: 返回文件内容
    S->>M: 系统消息加入名称、说明、路径
    M->>F: read_file 请求预算技能
    F->>B: 读取指定路径
    B-->>F: 预算规则
    F-->>M: ToolMessage 进入下一轮上下文
```

在 .venv/lib/python3.12/site-packages/deepagents 下按顺序定位：

| 源码 | 作用 |
| --- | --- |
| graph.py:1015 | 根据 skills 配置注册 SkillsMiddleware |
| middleware/skills.py:1221 | before_agent 检查已有 skills_metadata |
| middleware/skills.py:736、460 | 批量获取文件并解析元数据 |
| middleware/skills.py:1123、1196 | 格式化技能目录并追加到系统消息 |
| middleware/filesystem.py:2426 | read_file 调用后端读取内容 |
| middleware/skills.py:1307 | 显式指定 pinned_skills 时提前加载正文 |

同一会话已缓存元数据时，可在下一次调用的输入中传入 `"skills_metadata": None` 刷新目录。已读过的正文可能仍在历史消息里。要做干净对照，请开新会话。

## 4. 可选：让方舟模型自主选择

沿用 2.2 的 .env。真实请求可能产生费用，示例目录中的技能内容可能发送给模型。

```sh
uv run --locked python examples/05-agents/skills_demo.py budget --live
```

查看 [工具请求] 是否读取 /skills/trip-budget/SKILL.md，再核对回答是否给出小计 800 元、机动金 80 元、合计 880 元。实际模型可能跳过读取。正文探针只用于离线模型。

[上一节 · 并行与异步执行](05-parallel.md) · [第五阶段目录](README.md) · [下一节 · 能力组合](07-composition.md)
