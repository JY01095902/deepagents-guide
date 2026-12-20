# 6.6 Human-in-the-loop 人工审批

模型提出在杭州订两晚酒店。先把工具名和参数展示给用户，收到决定后再执行或跳过。

## 1. 在终端亲自审批

在项目根目录运行 [approval.py](../../examples/06-control/approval.py)。模型回复已预设，审批、中断和恢复实际运行。工具只在内存中记录模拟订单，无需 API Key。

```bash
uv run --locked --offline python examples/06-control/approval.py
```

```text
[模型执行]
[暂停] 工具执行次数 0
[待审批] book_hotel {'city': '杭州', 'nights': 2}
批准 a / 修改晚数 e / 拒绝 r：
```

先停在这里，确认工具执行次数为 0。每次运行选择一种操作，按回车提交。

| 输入 | 决策 | 预期结果 |
| --- | --- | --- |
| a | approve | 模拟预订杭州 2 晚，执行 1 次 |
| e，再输入 3 | edit | 直接批准修改后的杭州 3 晚，执行 1 次 |
| r | reject | 跳过这次预订，执行 0 次 |

拒绝后仍会看到第二次“模型执行”。模型收到拒绝反馈，可以继续回答。判断是否下单要看工具执行次数。

## 2. 注册审批规则

```python
agent = create_deep_agent(
    model=model,
    tools=[book_hotel],
    checkpointer=InMemorySaver(),
    interrupt_on={
        "book_hotel": {"allowed_decisions": ["approve", "edit", "reject"]}
    },
)
```

项目环境的 deepagents/graph.py 第 1027–1032 行会把规则传给 HumanInTheLoopMiddleware。无需再手动注册一次。要禁止修改，把 edit 从允许列表和终端选项中一起移除。

## 3. 取出待审批请求

```python
config = {"configurable": {"thread_id": "hotel-001"}}
result = agent.invoke({"messages": [("user", "帮我在杭州订两晚酒店。")]}, config=config)
```

第一次 invoke 在工具执行前返回。Checkpointer 保存进度，等待用户输入的是应用里的 input()。在网页中，可以把待审批参数展示在确认框里。

```text
模型提出 book_hotel → 审批中间件 → 返回 __interrupt__
                                      ↓
                                 用户做出决定
                                      ↓
                            同一线程 Command(resume=...)
                            ├─ approve → 使用原参数执行
                            ├─ edit    → 使用新参数执行
                            └─ reject  → 跳过工具，反馈原因
```

## 4. 提交决定并继续

```python
while result.get("__interrupt__"):
    actions = result["__interrupt__"][0].value["action_requests"]
    decisions = [review(action) for action in actions]
    result = agent.invoke(Command(resume={"decisions": decisions}), config=config)
```

本例每轮只有一个中断。review 按请求顺序生成决定。以修改为 3 晚为例，提交的是完整工具名称和参数。

```python
{"type": "edit", "edited_action": {
    "name": "book_hotel", "args": {"city": "杭州", "nights": 3}
}}
```

保持同一个 checkpointer 和 thread_id。InMemorySaver 仅在当前进程内有效，退出脚本再运行会开始新任务。需要跨进程审批时，参考 4.7 的持久化方案。

6.4 的权限校验仍然适用。真实预订时，服务端还要确认审批人有权处理这笔订单，并对修改后的参数重新校验。

## 5. 为什么审批时工具还没执行

打开 langchain/agents/middleware/human_in_the_loop.py 的 after_model（761）。它检查模型刚提出的调用，根据工具名和规则筛选需审批的动作。沿普通批量审批分支走到 interrupt（818），再进入 [6.7 的恢复机制](07-interrupt-resume.md)。

```mermaid
flowchart TD
    M["model 请求 book_hotel"] --> H["after_model 检查审批规则"]
    H -->|需要审批| I["interrupt 暂停，返回 action_requests"]
    I --> R["同一会话提交 Command 恢复"]
    R --> D{"本次决定"}
    D -->|approve| A["保留原调用"]
    D -->|edit| B["替换调用参数"]
    D -->|reject| C["生成拒绝回执，跳过该工具"]
    H -->|无需审批| P["工具执行前检查权限"]
    A --> P
    B --> P
    P -->|通过| T["执行工具并返回回执"]
    P -->|不通过| X["拦截并返回原因"]
```

图中的权限检查需要应用自行配置。[6.8 的 Policy](../../examples/06-control/controlled_trip.py) 演示了两个独立决定。用户同意代表业务意愿，执行者权限由服务端上下文确定。访客即使批准也不能下单。批量审批按 action_requests 顺序提交 decisions，不能按工具名称重新排序。

[上一节 6.5](05-execution-limits.md) · [第六阶段目录](README.md) · [下一节 6.7 中断与恢复](07-interrupt-resume.md)
