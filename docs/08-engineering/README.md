# 08 工程化

把第七阶段的差旅助手逐步改造成可观测、可测试、可部署的后端服务。

| 章节 | 动手目标 |
| --- | --- |
| [8.1 项目架构设计](01-architecture.md) | 拆分目录与模块，集中管理配置，通过参数注入依赖 |
| [8.2 Logging 日志系统](02-logging.md) | 记录结构化日志、请求 ID 和工具调用 |
| [8.3 Tracing 链路追踪](03-tracing.md) | 用 LangSmith 追踪执行链路、Token 消耗和耗时 |
| [8.4 Debugging 调试](04-debugging.md) | 通过 LangGraph Studio、状态检查、历史回放与 Time Travel 定位问题 |
| [8.5 Testing 自动化测试](05-testing.md) | 编写单元测试，用模拟模型做集成测试 |
| [8.6 Evaluation 效果评估](06-evaluation.md) | 建立评估集，结合 LLM-as-a-Judge 和工具调用准确率比较版本 |
| [8.7 API 服务化](07-api.md) | 用 FastAPI 提供对话、SSE 流式响应和审批恢复接口 |
| [8.8 多用户与并发管理](08-sessions.md) | 隔离用户和会话，管理异步并发与任务队列 |
| [8.9 性能与成本优化](09-performance.md) | 统计 Token，实践缓存、模型路由与限流 |
| [8.10 部署与运维](10-deployment.md) | Docker 部署、环境配置、健康检查与监控告警 |
| [8.11 综合实践](11-capstone.md) | 集成企业差旅助手后端，验证从请求到审批恢复的完整流程 |

[8.4.1 Studio 图形调试](04-studio.md) · 从模型节点创建分支，复现并修正工具参数。

## 阶段实践

[8.11 综合实践](11-capstone.md) 用 Docker Compose 启动 Nginx、两个独立 API、MongoDB 和 Redis，验证流式核算、预订中断、跨实例审批与会话隔离。会话亲和性与无状态服务设计见 [8.10](10-deployment.md)。

[学习路线](../../README.md) · [开始 8.1](01-architecture.md)
