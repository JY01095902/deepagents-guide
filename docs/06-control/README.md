# 06 执行控制

让旅行助手的执行过程可观测、可限制、可暂停、可恢复。

| 章节 | 动手目标 |
| --- | --- |
| [6.1 Middleware 运行机制](01-middleware.md) | 对照源码、执行图和日志，定位六种 Hook |
| [6.2 自定义 Middleware](02-custom-middleware.md) | 记录日志、更新状态、拦截请求 |
| [6.3 模型调用控制](03-model-control.md) | 实现模型切换、重试和降级 |
| [6.4 工具调用控制](04-tool-control.md) | 拦截、修改和限制工具调用 |
| [6.5 执行限制](05-execution-limits.md) | 管理调用次数、Token 预算和执行时间 |
| [6.6 Human-in-the-loop](06-human-in-the-loop.md) | 为敏感工具配置人工审批 |
| [6.7 Interrupt & Resume](07-interrupt-resume.md) | 保存中断状态，恢复原任务 |
| [6.8 综合实践](08-controlled-trip.md) | 构建带权限控制和审批的旅行助手 |

## 阶段实践

沿用第五阶段的旅行团队。天气、景点查询和预算计算自动执行。模拟订酒店和买车票前暂停审批，批准后继续，拒绝后调整行程。加入调用限制、异常重试和执行日志。

[学习路线](../../README.md) · [开始 6.1](01-middleware.md)
