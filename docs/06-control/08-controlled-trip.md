# 6.8 综合实践｜带审批的旅行助手

一人从上海到杭州玩两天，预算 1000 元。自动查询天气、景点、交通并核算费用。订酒店和买车票分别由你决定。

## 1. 先跑一次

在项目根目录执行 [controlled_trip.py](../../examples/06-control/controlled_trip.py)。无需 API Key，无真实下单。模型的调用顺序、报价和首次超时已预设，子智能体、工具、中间件、检查点和审批实际运行。

```bash
uv run --locked --offline python examples/06-control/controlled_trip.py
```

第一轮超时后自动重试。三个子智能体并行查询，日志顺序可能不同。主助手用固定报价调用 calculate。车票 100、酒店 400、餐饮 200、市内交通 100、门票 0，加 10% 机动金，预计 880 元，未含返程。

先输入 r 回车拒绝酒店，再输入 a 回车批准车票。关键日志如下。

```text
[暂停] 已下单 0 笔
[待审批] 杭州酒店一晚 400 元
批准 a / 拒绝 r：r
[待审批] 上海到杭州 16:00 单程车票一张 100 元
批准 a / 拒绝 r：a
[工具] buy_ticket 已模拟购买上海到杭州 16:00 车票
[模拟订单] 1 笔，合计 100 元
[行程] 16:00 乘车去杭州；暂不安排杭州过夜
```

880 元是原方案估算。100 元只统计实际执行的模拟订单。示例根据订单记录调整行程提示，未重新计算完整行程费用。

## 2. 再试权限与限额

```bash
uv run --locked --offline python examples/06-control/controlled_trip.py guest
uv run --locked --offline python examples/06-control/controlled_trip.py limit
```

| 模式 | 酒店 | 车票 | 最终订单 |
| --- | --- | --- | --- |
| normal（默认） | a | a | 2 笔，500 元 |
| normal | a | r | 仅酒店，400 元 |
| normal | r | a | 仅车票，100 元 |
| normal | r | r | 0 笔 |
| guest | a | a | 工具执行前两次权限检查均拒绝，0 笔 |
| limit | 无需输入 | 无需输入 | 第一轮查询完成后停止，0 笔 |

guest 故意让访客走到审批界面。即使两个选项都批准，Policy.wrap_tool_call 仍会按应用传入的 UserContext 校验权限。真实系统应在展示审批内容前验证审批人身份，并在下单时再次检查。

## 3. 对照代码看执行顺序

```text
主模型第 1 轮（首次超时，重试成功）
  ├─ 天气、景点、交通子智能体并行查询
  └─ calculate 核算预算
主模型第 2 轮 ← limit 模式会在这一轮前停止
  ↓
提出 book_hotel 和 buy_ticket → 一次中断，两项审批
  ↓
同一 thread_id 提交两项决定
  ├─ reject → 跳过该工具
  └─ approve → Policy 检查权限 → 有权限才写入模拟订单
主模型第 3 轮 → 应用按订单记录输出行程
```

| 章节 | 在代码中找什么 |
| --- | --- |
| 5.8 | 复用 travel_team 的 ROLES 和 calculate，子智能体只配查询工具 |
| 6.1–6.2 | middleware 注册列表和 Policy 的工具日志 |
| 6.3 | ModelRetryMiddleware 仅对超时重试一次 |
| 6.4 | Policy 在执行敏感工具前检查 context.can_book |
| 6.5 | thread_limit 跨暂停与恢复累计主模型轮次，默认 3，limit 为 1 |
| 6.6 | interrupt_on 为两个固定报价工具开启审批 |
| 6.7 | InMemorySaver 保存进度，Command 恢复同一线程 |

正常模式有 3 轮主模型调用，日志却有 4 次尝试，因为第一轮的重试也会打印。子智能体调用另计。本例只启用轮次限制，Token 和时间限制见 [6.5](05-execution-limits.md)。

## 4. 为什么可以分别审批两笔订单？

```python
actions = result["__interrupt__"][0].value["action_requests"]
decisions = [review(action) for action in actions]
payload = Command(resume={"decisions": decisions})
```

本例中两项操作属于同一个中断。应用按请求顺序收集决定，全部收齐后再提交一次。恢复时使用原来的 config 和 context。只输入第一项时，两笔订单都还没有执行。

本例的检查点和订单都在内存中。退出后重新运行会开始新任务。真实交易还需要持久化订单，并通过业务订单号防止重复提交。

[上一节 6.7](07-interrupt-resume.md) · [第六阶段目录](README.md) · [学习路线](../../README.md) · [下一阶段 07 生态集成](../07-integration/README.md)
