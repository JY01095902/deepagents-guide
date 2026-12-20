# 8.10 部署与运维

本节把 8.8 的多用户差旅助手装进 Docker。先发一次对话，再模拟维护，观察 **进程仍然存活、业务停止接单、监控触发告警**，最后恢复服务。

## 1. 总览

```text
浏览器 / curl ── 127.0.0.1:8008 ──► api:8000
                                    ├─ /chat、/chat/stream、/resume
                                    │     └─ 会话调度 → Deep Agent → 模拟模型 + 酒店工具
                                    ├─ /livez   进程能否响应
Docker 每 5 秒检查 ─────────────────► /readyz  是否接单
                                    └─ /metrics ◄── Prometheus 每 5 秒抓取
                                                         │
浏览器 ── 127.0.0.1:9090/alerts ──────────────────────► 查看告警
```

容器内用服务名 `api:8000` 互访。宿主机通过 8008 访问 API。两个端口只绑定本机。模型沿用 [TripDemoModel](../../examples/08-engineering/travel_app/api_agent.py)，无需方舟密钥，无真实预订或模型费用。首次构建需要联网拉取镜像和依赖。

## 2. 启动并验证

启动 Docker Desktop，在项目根目录执行。后续命令都在同一终端、同一目录运行。

```bash
cd deploy/trip
export TRIP_ALICE_TOKEN="$(openssl rand -hex 32)"
export TRIP_BOB_TOKEN="$(openssl rand -hex 32)"
export TRIP_CONCURRENCY=2
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
```

预期 api 为 healthy，prometheus 为 running。若启动失败，运行 `docker compose logs --tail=80 api prometheus`。确认端口 8008、9090 空闲。

```bash
curl -fsS http://127.0.0.1:8008/livez
curl -fsS http://127.0.0.1:8008/readyz
curl -fsS http://127.0.0.1:8008/chat \
  -H "Authorization: Bearer $TRIP_ALICE_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"thread_id":"trip-01","message":"杭州房费460元"}'
curl -fsS http://127.0.0.1:8008/metrics
```

预期依次看到 `{"alive":true}`、`{"ready":true}`、状态为 `completed` 的回答。全新实例只请求一次对话后，指标如下。

```text
trip_ready 1
trip_requests_total 1
trip_errors_total 0
trip_rejected_total 0
```

## 3. 镜像和环境配置

[Dockerfile](../../deploy/trip/Dockerfile) 先复制依赖清单，用 uv 按锁文件同步项目依赖，再单独安装 FastAPI 和 Uvicorn，最后复制业务代码。只改 Python 文件时可复用依赖层。Web 依赖单独指定版本，传递依赖未全部锁定。正式发布前应统一锁定依赖、测试镜像并按摘要部署。

[构建白名单](../../deploy/trip/Dockerfile.dockerignore) 只放行清单和应用源码。进程以普通用户运行，根文件系统只读，临时文件写到容器的 /tmp。由 [Compose](../../deploy/trip/compose.yaml) 在启动时传入配置。

| 配置 | 生效时间 | 如何修改 |
| --- | --- | --- |
| 两个 TRIP_*_TOKEN | 创建应用时校验，须不同、非空、ASCII 且无空白 | 重新导出后重建容器，客户端同步切换 |
| TRIP_CONCURRENCY | 创建 Sessions 时确定，默认 2 | 正整数，限制同时执行的任务数 |
| Uvicorn Worker | 进程启动时固定为 1 | 当前会话、审批、锁和指标都在进程内，扩容前先看 [8.8](08-sessions.md) |
| /tmp/trip-drain | 每次接单和探测时读取 | 创建即暂停，删除即恢复，容器停止后丢失 |

例如把并发上限改为 4，执行以下命令。重建会清空会话和待审批任务，建议做完演练再试。

```bash
export TRIP_CONCURRENCY=4
docker compose up -d --force-recreate --wait api
```

普通 restart 沿用旧容器配置。当前令牌只用于本机教学，有 Docker 管理权限的人能查看容器环境变量。避免分享完整的 compose config 输出。线上用密钥管理服务和正式鉴权，限制指标接口的访问范围。

## 4. 健康检查与维护演练

[部署入口](../../examples/08-engineering/travel_app/ops.py) 在构建 Agent 后才开始服务。探针不调用模型，不创建会话。当前就绪检查仅反映维护开关。将来接入共享数据库后，可给必需依赖增加有超时和缓存的就绪检查。

打开 [Targets](http://127.0.0.1:9090/targets) 和 [Alerts](http://127.0.0.1:9090/alerts)，确认 trip 为 UP。暂停接单并查看 HTTP 状态行。

```bash
docker compose exec api touch /tmp/trip-drain
curl -i http://127.0.0.1:8008/livez
curl -i http://127.0.0.1:8008/readyz
curl -i -X POST http://127.0.0.1:8008/chat
docker compose ps
```

| 观察位置 | 维护期间的预期现象 |
| --- | --- |
| /livez | 200，事件循环仍可响应 |
| /readyz、新对话、流式对话、审批恢复 | 503，在途请求继续执行，历史仍可读 |
| Docker | 启动宽限期后连续 3 次探测失败，显示 unhealthy |
| Prometheus | 抓取仍为 UP，trip_ready 降为 0，TripNotReady 从 Pending 进入 Firing |

等约 40 秒刷新 Alerts。Docker 的健康状态只用于标记，`unless-stopped` 根据容器退出情况重启。这里由应用中间件直接拒绝新任务。恢复时无需重启。

```bash
docker compose exec api rm -f /tmp/trip-drain
curl -i http://127.0.0.1:8008/readyz
curl -fsS -H "Authorization: Bearer $TRIP_ALICE_TOKEN" \
  http://127.0.0.1:8008/threads/trip-01
```

预期返回 200，原会话仍在。下一轮成功探测后恢复 healthy，指标更新并重新评估后告警解除。

## 5. 如何判断故障

[抓取配置](../../deploy/trip/prometheus.yml) 每 5 秒采样和评估。[告警规则](../../deploy/trip/alerts.yml) 中的 for 表示条件必须连续成立多久。下面是教学阈值。

| 告警 | 条件 | 排查顺序 |
| --- | --- | --- |
| TripTargetDown | up 为 0 持续 30 秒 | 查 Targets 的错误、容器状态、服务名和端口 |
| TripNotReady | trip_ready 为 0 持续 30 秒 | 确认是否有维护操作，检查临时标记 |
| TripHighErrors | 近 5 分钟估算请求量至少 20，5xx 比例超过 5%，持续 1 分钟 | 查 API 日志，按 8.2、8.3 的方法定位模型或工具异常 |

在 [Prometheus 查询页](http://127.0.0.1:9090/query) 输入以下表达式，观察最近 5 分钟业务请求的 HTTP 服务端错误百分比。无流量时分母为 0，可能显示 NaN。

```promql
100 * increase(trip_errors_total[5m]) / increase(trip_requests_total[5m])
```

计数器随进程重启归零。维护拒绝单独计入 trip_rejected_total。已放行的三个业务入口计入分母，包括鉴权失败。SSE 返回 200 后的 error 事件不计入 HTTP 5xx。线上还应在事件生成器中统计失败、首字耗时和完成耗时，并在模型调用处接入 [8.9 的用量统计](09-performance.md)。避免把用户 ID、会话 ID、对话正文放进指标标签。

本例在 Alerts 页面显示告警。要主动推送到值班群，还需配置 Prometheus 的 alerting.alertmanagers，启动 Alertmanager 并配置接收端、分组和重复通知间隔。上线前用维护演练验证触发和恢复两条通知，并从外部监控 Prometheus 自身。

## 6. 发布和清理

发布前先处理待审批任务，暂停接单，确认在途任务已结束。当前示例没有自动等待业务清空的发布脚本。替换容器后，先检查 readyz，再用真实对话路径做冒烟测试。回滚镜像也无法恢复内存里的历史记录。

```bash
docker compose exec prometheus promtool check config /etc/prometheus/prometheus.yml
docker compose logs --tail=50 api
docker compose down
unset TRIP_ALICE_TOKEN TRIP_BOB_TOKEN TRIP_CONCURRENCY
```

参考 [Docker Compose 健康检查与重启策略](https://docs.docker.com/reference/compose-file/services/#healthcheck) 和 [Prometheus 告警规则](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)。

## 7. 多实例部署与会话亲和性

假设部署了 A、B、C 三个 API 实例。Alice 发起预订时命中 A，审批时命中 B。若每个实例都沿用本节的内存实现，会发生什么？

```text
Alice ── POST /chat ──────► 网关 ──► A 保存检查点，返回 interrupt_id
      └─ POST /resume ────► 网关 ──► B 查不到待审批记录，返回 409
      └─ GET /threads ────► 网关 ──► C 返回空列表
```

一次 SSE 连接建立后由接收它的实例持续发送事件。断线重连、审批和下一轮对话都是新的 HTTP 请求，可能落到不同实例。容器内多个 Uvicorn Worker 也各有自己的内存。即使固定到同一容器，也可能由不同进程处理。

### 7.1 如何让同一用户优先命中同一实例

会话亲和性（Sticky Session）由网关或负载均衡器实现。先决定哪些请求要放在一起。

| 路由依据 | 适用场景 | 局限 |
| --- | --- | --- |
| 来源 IP | 简单内网实验 | 多人共用出口会集中在一台机器，切换网络后可能换实例 |
| 网关签发的粘性 Cookie | 同一浏览器连续访问 | 换设备、清除 Cookie 后需要重新选择 |
| 租户 + 用户 ID | 希望同一用户的全部会话命中同一实例 | 重度用户可能造成单机热点 |
| 租户 + 用户 ID + 会话 ID | 只要求同一会话稳定，允许不同会话分散 | 各接口都要能提取相同的键 |

以用户为单位，网关先验证身份，用可信身份生成路由键。忽略客户端自行声明的用户头。示意伪代码如下。

```python
identity = authenticate(request)
key = (identity.tenant_id, identity.user_id)
target = ring_of_healthy_instances.lookup(key)
forward(request, target)
```

```text
Alice / 杭州 ──┐
Alice / 上海 ──┴──► hash(租户, Alice) ──► A
Bob   / 杭州 ─────► hash(租户, Bob)   ──► B
```

所有网关需使用相同的稳定哈希算法、节点标识和成员视图。直接对实例数取模，扩容时许多键会重新映射。一致性哈希可以减少迁移，节点故障或下线仍可能换实例。亲和性也不能阻止两个请求同时修改同一会话。

若按会话路由，当前 /chat 和 /resume 把 thread_id 放在 JSON 里，历史接口放在路径中。可统一改成带会话 ID 的路径供网关提取，后端仍要校验归属。GET /threads 跨多个会话，需要共享索引。

### 7.2 无状态 API 如何恢复有状态的 Agent

无状态指更换 API 实例后，下一次请求仍能取回继续执行所需的数据。每个进程可以复用编译好的图、模型客户端和连接池。

```text
        网关（鉴权、负载均衡、可选亲和性）
                    │
            ┌───────┼───────┐
            A       B       C     各自持有 Agent 图
            └───────┼───────┘
                    ├─ MongoDB 等持久库 → 检查点、会话目录、长期记忆
                    ├─ Redis 等共享协调服务 → 会话互斥、全局限流
                    ├─ 订单服务 → 幂等键、执行结果
                    └─ 沙箱管理器 → 会话与 sandbox_id 的映射
```

| 资源 | 当前实现 | 多实例改造与生命周期 |
| --- | --- | --- |
| 短期状态和中断 | InMemorySaver | 共享持久化 Checkpointer，按会话保存，覆盖等待审批的时长 |
| 会话列表与归属 | Sessions.threads | 持久化会话表，按租户、用户查询，删除时同步清理检查点 |
| 长期偏好 | 当前 API 未接入 | Store 按租户和用户划分命名空间，跨会话保留 |
| 会话互斥 | Sessions.busy | 每次执行或恢复时获取共享锁，结束或中断后释放，等待人工审批期间不持锁 |
| 并发额度 | 每进程 Semaphore | 3 个实例各 2 个槽位可同时执行 6 个任务。若上游只允许 2 个，需共享配额或队列 |
| 沙箱 | 按需接入 | 持久化有归属的映射，重连前检查权限与存活状态，过期后回收，重要文件另存 |
| 监控 | 单目标 api:8000 | 分别抓取各实例，按实例检查存活，先计算各自的 rate 再汇总 |

**一次跨实例审批的顺序**

1. A 校验身份，取得会话锁，执行至中断。保存检查点后返回审批信息，释放锁和并发槽位。
2. B 收到恢复请求，重新鉴权，取得同一会话锁，再读取最新检查点，校验 interrupt_id 和审批权限。
3. B 执行恢复，预订工具向订单系统传递稳定的业务操作 ID。即使成功下单后进程在保存检查点前崩溃，重试也能查回原订单。
4. C 读取共享会话目录与检查点，展示处理结果。锁租约失效时应阻止旧执行者继续写入，详见 [8.8](08-sessions.md)。

### 7.3 怎么验证改造有效

先关闭亲和性，分别指定 A 发起、B 恢复、C 查询。再测试 A 在中断落库后退出，以及两个实例同时批准同一请求。验收时核对最终历史、审批状态和订单数量，单看 HTTP 200 无法证明只下了一次单。

本节 Compose 仍固定宿主机端口、单实例、单 Worker。直接增加副本会遇到端口冲突。实际改造时只给网关发布宿主机业务端口，各 API 使用内部网络并配置服务发现。先完成共享状态与并发控制，再增加副本，最后按缓存命中率决定是否启用亲和性。

[上一节 8.9](09-performance.md) · [第八阶段目录](README.md) · [下一节 8.11](11-capstone.md)
