# 5.7 Tools、Skills、Subagents 怎么选？

用同一个问题对比两种方案。“一人车票 300 元，住宿 500 元，按旅行预算规范估算总额。”

## 1. 先跑对照实验

在项目根目录执行 [budget_team.py](../../examples/05-agents/budget_team.py)，无需密钥。

```sh
uv run --locked --offline python examples/05-agents/budget_team.py
```

找到两组 [主图工具回执]。两组都得到 880 元，但主助手看到的过程不同。

| 模式 | 谁读规则和计算 | 主图工具回执 |
| --- | --- | --- |
| direct | 主助手 | read_file、calculate |
| team | 预算助手 | task |

加上 `--mode direct` 或 `--mode team` 可单独运行一组。示例预设模型请求、10% 参数和回答，真实执行文件读取、计算和委派。修改技能文件不会自动改变模拟模型的参数。

## 2. 对照三种职责

| 需求 | 选用 | 打开代码看哪里 |
| --- | --- | --- |
| 给定金额和比例，准确算出总额 | Tool | calculate 函数 |
| 说明如何区分个人和团队费用、缺项如何标注 | Skill | [预算规范](../../examples/05-agents/skills/trip-budget/SKILL.md) |
| 独立核对大量票据，再把结论交给行程助手 | Subagent | run() 中的 budget 角色 |

```mermaid
flowchart TD
    A["主助手"] -->|直接处理| B["主助手读取技能"]
    B --> C["主助手调用 calculate"]
    A -->|task 委派| D["预算助手读取技能"]
    D --> E["预算助手调用 calculate"]
    E --> F["主助手收到 task 回执"]
```

## 3. 实际开发如何选择

先问能否用一个函数稳定完成。能就写工具。如果还需要模型遵循可复用的操作规范，再加技能。如果这项工作需要独立的多轮调查、专属工具或大量中间资料，再考虑子智能体。

本题只算两笔费用，直接方案更简单。若 10% 是不可变的业务要求，可在工具内固定或校验比例。技能说明本身不能强制执行。

## 4. 对照本地源码

在 .venv/lib/python3.12/site-packages/deepagents/graph.py 搜索 subagent_skills。当前项目在第 817 行附近为子角色注册 SkillsMiddleware。示例把 tools 和 skills 显式配置在实际处理预算的角色上。主助手用 task 获取结果，无需重复注册 calculate。

[上一节 · Skills](06-skills.md) · [第五阶段目录](README.md) · [下一节 · 综合实践](08-team.md)
