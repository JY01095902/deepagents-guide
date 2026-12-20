# 1.4 Deep Agents 在循环上增加了什么？

**Deep Agents 复用 LangChain 的 Agent Loop，通过工具、中间件和存储后端扩展它。** 下表列出可用能力，部分需要显式配置。

| 能力 | 解决的问题 | 如何接入循环 |
| --- | --- | --- |
| 任务规划（Planning） | 多步任务如何跟踪进度？ | 配置 `TodoListMiddleware`，让模型通过 `write_todos` 更新任务列表 |
| 文件系统（Filesystem） | 中间结果放在哪里？ | 模型通过文件工具读写资料，默认的 `StateBackend` 将文件保存在状态中 |
| 子智能体（Subagents） | 如何分工并隔离上下文？ | 主智能体通过 `task` 委派任务，子智能体运行自己的循环并返回结果 |
| 上下文管理（Context Management） | 消息和工具结果太长怎么办？ | 中间件压缩历史消息，或把大型工具结果转存到文件 |
| 记忆（Memory） | 如何跨会话复用项目规范？ | 配置记忆文件来源和持久化后端，在新会话中加载规范 |
| 技能（Skills） | 如何复用专业工作流程？ | 配置技能目录，按需读取对应的 `SKILL.md` |
| 人工审批（Human-in-the-loop） | 如何让用户控制敏感操作？ | 配置审批规则和检查点，在工具执行前暂停，收到决定后恢复 |

## 三层调用关系

```text
Deep Agents · create_deep_agent()   组装提示词、工具、中间件和后端
└── LangChain · create_agent()      定义模型节点、工具节点和条件路由
    └── LangGraph · StateGraph      编译执行图，运行时调度节点并合并状态
```

以“比较五座城市的天气，生成出行报告，确认后发给团队”为例，模型可以用工具更新计划、委派查询、写入报告。上下文压缩由中间件按需触发，发送前的审批由配置好的规则触发。**模型可以主动选择工具，框架也能在执行过程中自动介入。**

## 从构造参数追到中间件

打开本地 Deep Agents 0.7.53 的 deepagents/graph.py，沿 create_deep_agent 的主智能体分支阅读。工具清单受模型配置、权限和自定义中间件影响。

```text
create_deep_agent(model, backend, skills, memory, interrupt_on, ...)
  ├─ 初始化后端与内联子智能体
  ├─ 组装核心中间件和模型配置提供的扩展
  ├─ 按参数追加技能、记忆和审批
  ├─ 合并用户中间件，处理排除项和私有字段
  └─ create_agent(...) → 编译图 → with_config(...) → 可执行 Agent
```

| 源码位置 | 条件和行为 | 如何观察 |
| --- | --- | --- |
| 969–1000 | 文件系统及摘要等核心能力，有内联子智能体时加入 SubAgentMiddleware | [3.3 文件工具](../03-core/03-filesystem.md)、[5.3 task](../05-agents/03-task.md) |
| 1001–1015 | 应用模型配置的扩展，skills 有配置时创建 SkillsMiddleware | [5.6 读取技能正文](../05-agents/06-skills.md) |
| 1016–1033 | 配置 memory 加载记忆文件，有有效审批配置时加入审批中间件 | [4.6 记忆](../04-context/06-memory.md)、[6.6 审批](../06-control/06-human-in-the-loop.md) |
| 1042–1095 | 合并自定义中间件，传递 checkpointer、store 和状态定义，构建执行图 | [6.1 节点和包装链](../06-control/01-middleware.md) |

传入 `skills=["/skills/"]` 时，工厂已经替你创建对应中间件。[3.2](../03-core/02-planning.md) 显式加入 TodoListMiddleware，便于在不同配置下观察规划行为。模型可以自主选择是否更新清单。

源码入口：[Deep Agents 组装中间件](https://github.com/langchain-ai/deepagents/blob/main/libs/deepagents/deepagents/graph.py#L969) · [LangChain 构建条件路由](https://github.com/langchain-ai/langchain/blob/master/libs/langchain_v1/langchain/agents/factory.py#L1764) · [LangGraph 合并消息](https://github.com/langchain-ai/langgraph/blob/main/libs/langgraph/langgraph/graph/message.py#L69)

---

[上一节 · 执行循环](03-agent-loop.md) · [章节目录](README.md)
