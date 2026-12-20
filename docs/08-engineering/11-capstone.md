# 8.11 综合实践 · 多实例差旅助手

客户端只访问 **http://127.0.0.1:8080**。Nginx 把请求分配给两个独立的 Deep Agent 进程。发起预订、查询历史和恢复审批可以由不同实例完成。模型与酒店订单沿用教学模拟。

## 1. 部署架构

```text
浏览器 / capstone.py
         │ HTTP、SSE、Bearer Token
         ▼
   Nginx :8080                 唯一对宿主机发布的端口
     ┌───┴─────────┐
     ▼             ▼
 api-a:8000    api-b:8000      每个容器一个 Uvicorn 进程
     └───┬─────────┘
         ├── mongo:27017       会话目录、检查点和中断
         └── redis:6379        同一会话的执行锁
```

生产中通常由负载均衡器提供统一地址。已有云负载均衡器或 Ingress 能完成转发、超时控制和流式传输时，可以复用。本例使用 [Nginx 配置](../../deploy/cluster/nginx.conf) 演示这层职责。Nginx 只加入 front 网络，数据库只加入 storage 网络，两个 API 同时连接这两个网络。

| 资源 | 存放位置 | 生命周期 |
| --- | --- | --- |
| Nginx | front 网络 | 每个新请求独立选择上游，一条 SSE 响应由选中的实例持续发送 |
| Agent 图、数据库客户端、并发槽位 | 每个 API 进程各一份 | 随进程创建和释放，每实例最多同时执行 2 个任务 |
| 会话目录 | MongoDB 的 trip.threads | 按用户列出会话，重启后保留 |
| 消息、待办中断和执行进度 | trip.checkpoints、trip.checkpoint_writes | 由 MongoDBSaver 管理，随 MongoDB 数据卷保留 |
| 互斥锁 | Redis 的 trip:lock:用户:会话 | 每次执行或恢复时获取，正常结束或暂停时释放，最长租约 60 秒 |

## 2. 构建与启动

从**项目根目录**操作，后续命令保持在同一终端。需要 Docker Desktop 或 Docker Engine + Compose v2。客户端使用项目已有的 Python 3.12 和 httpx。API 的额外依赖写在 [Dockerfile](../../deploy/cluster/Dockerfile)，首次构建会下载镜像并在容器镜像中安装依赖。无需修改宿主机的 Python 环境。

```bash
export TRIP_ALICE_TOKEN="$(openssl rand -hex 32)"
export TRIP_BOB_TOKEN="$(openssl rand -hex 32)"
export COMPOSE_FILE=deploy/cluster/compose.yaml
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
curl -fsS http://127.0.0.1:8080/gateway-health
for i in 1 2 3 4 5 6; do
  curl -fsS http://127.0.0.1:8080/readyz
  echo
done
```

预期五个服务均为 healthy。/gateway-health 由 Nginx 直接返回 ok。/readyz 经过代理，由被选中的 API 检查 MongoDB 和 Redis。正常情况下多次请求可以看到 `{"instance":"a"}` 和 `{"instance":"b"}`。如果只有一个实例响应，检查 `docker compose ps` 和 `docker compose logs --tail=80 nginx api-a api-b`。容器启动后可用 `docker compose exec nginx nginx -t` 验证配置。不要分享包含令牌的完整 Compose 配置。

### 2.1 Nginx 怎样选择实例

- **转发**。两个上游权重相同，默认轮询，无需会话亲和性。共享检查点允许任一实例恢复审批，Redis 负责同会话互斥。并发流量和故障会影响顺序。
- **服务发现**。upstream 使用共享 zone 和 Docker 内置 DNS 127.0.0.11，resolve 允许重新解析容器地址。替换容器后地址更新可能需要几秒。
- **流式输出**。使用 HTTP/1.1，关闭响应缓冲和代理缓存。proxy_read_timeout 35s 限制连续两次从上游读取之间的空闲时间。接入慢模型时要同时检查应用超时、锁租约和 SSE 心跳。
- **故障处理**。Compose 启动时等待两个 API 就绪。运行期间 Nginx 根据连接错误、超时、502 和 504 被动判断故障，暂时避开失败节点 10 秒。它不会主动轮询 /readyz，也不会因一次业务 409 就摘除节点。已发送到上游的 POST 不启用非幂等重试。流式输出中途断线时应先查询会话，确认执行进度。
- **诊断**。应用在响应头 X-Trip-Instance 中返回 a 或 b，方便检查实际路由。公开部署时可将实例信息仅写入内部日志。

用 curl 直接观察 SSE。响应头中应出现实例标识，事件依次包含 start、delta 和 done。离线模型很快，多个事件可能几乎同时到达。

```bash
curl -iN http://127.0.0.1:8080/chat/stream \
  -H "Authorization: Bearer $TRIP_ALICE_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"thread_id":"gateway-demo","message":"杭州房费460元"}'
```

## 3. 跨实例审批

```bash
.venv/bin/python examples/08-engineering/capstone.py
.venv/bin/python examples/08-engineering/capstone.py --decision reject
```

[验收脚本](../../examples/08-engineering/capstone.py) 每次创建新会话。默认全部请求经过同一网关。方括号来自实际响应头，下面是一种可能的路由顺序。

```text
thread_id <本次会话 ID>
[A] 流式核算 示例制度·杭州住宿：上限 400 元，房费 460 元，超出 60 元。
[B] 等待审批 book_hotel
[B] Bob 尝试处理 Alice 的审批 409
[A] Alice 模拟预订成功：杭州 1 晚。
[B] 重复审批 409，历史已更新
```

拒绝路径会显示「已拒绝，未提交订单。」。两次演练均检查共享会话目录、待审批信息和最终历史。Bob 使用自己的身份访问同名会话，查不到 Alice 的中断。示例由本人确认预订，主管审批还需要单独的授权规则。

## 4. 验证重启恢复

**终端一** 在项目根目录运行，出现等待提示后先不要按回车。

```bash
.venv/bin/python examples/08-engineering/capstone.py --pause
```

**终端二** 在项目根目录执行。直接使用容器名称筛选标签，无需复制令牌或重新生成配置。

```bash
docker ps --filter label=com.docker.compose.project=trip-cluster
docker restart trip-cluster-api-a-1 trip-cluster-api-b-1
docker ps --filter label=com.docker.compose.project=trip-cluster
curl --retry 15 --retry-delay 2 --retry-all-errors -fsS http://127.0.0.1:8080/readyz
```

如果 Compose 使用了不同容器名，以 docker ps 显示为准。等两个 API 都恢复 healthy，网关探测成功后回到终端一按回车。此时无论命中哪个实例，都应能从 MongoDB 读取重启前的 interrupt_id 并恢复执行。

回到终端一，查看 MongoDB 中实际保存的记录。把第一行换成本次输出的会话 ID，保留 alice 前缀。

```bash
TID='alice:替换为本次会话ID'
docker compose exec -T mongo mongosh trip --quiet --eval "db.threads.findOne({_id:'$TID'})"
docker compose exec -T mongo mongosh trip --quiet --eval "db.checkpoints.countDocuments({thread_id:'$TID'})"
docker compose exec -T redis redis-cli TTL "trip:lock:$TID"
```

检查点数量应大于零。正常完成后 TTL 返回 -2，表示锁键已不存在。等待人工审批期间也应释放锁。

## 5. 验证并发和锁

```bash
.venv/bin/python examples/08-engineering/capstone.py --race
```

客户端同时向网关提交两次相同审批，可能落到同一实例或不同实例，预期一个 200、一个 409。后者可能因抢锁失败或审批已经完成而返回。要单独验证抢锁失败，可手动占用一个专用测试会话 15 秒，立即向两个实例发送请求。

```bash
docker compose exec -T redis redis-cli SET trip:lock:alice:lock-test test-owner NX EX 15
for i in 1 2; do
  curl -i "http://127.0.0.1:8080/chat" \
    -H "Authorization: Bearer $TRIP_ALICE_TOKEN" \
    -H 'Content-Type: application/json' \
    -d '{"thread_id":"lock-test","message":"杭州房费460元"}'
done
docker compose exec -T redis redis-cli GET trip:lock:alice:lock-test
```

SET 应返回 OK，两个请求都应返回 409「会话正在运行」，GET 应仍为 test-owner。等 15 秒后只重跑 for 循环，两个串行请求应均为 200。

### 5.1 可选实验 · 指定 A 发起、B 恢复

要严格验证跨实例行为，可临时叠加 [direct.yaml](../../deploy/cluster/direct.yaml)，给两个 API 增加仅本机可见的端口。切换配置可能重建 API 容器，请先结束在途请求。以下命令沿用第 2 节的环境变量。

```bash
docker compose -f deploy/cluster/compose.yaml -f deploy/cluster/direct.yaml up -d --wait
.venv/bin/python examples/08-engineering/capstone.py --direct
.venv/bin/python examples/08-engineering/capstone.py --direct --race
docker compose -f deploy/cluster/compose.yaml up -d --wait
```

--direct 通过 8011 发起、8012 恢复，再通过 8011 检查最终历史。搭配 --race 会向两个端口各提交一次审批。最后一条命令恢复只发布 8080 的默认配置。

## 6. 对照源码看执行顺序

1. [cluster.py](../../examples/08-engineering/travel_app/cluster.py) 在进程启动时创建 MongoDBSaver、Redis 客户端和 ClusterSessions。两套应用使用相同数据库与键规则。
2. [api.py](../../examples/08-engineering/travel_app/api.py) 从令牌解析用户，进入 claim。先等本地槽位，再用 Redis 的 SET NX EX 原子抢锁，给本次请求生成随机持有者标识。Redis 不可用时停止执行。
3. 持锁后才读取最新检查点。普通对话遇到待审批操作返回 409，恢复请求还要比对 interrupt_id。验证通过后更新会话目录，执行图或传入 Command(resume=...)。SSE 路径覆盖整个流式执行，响应开始后的错误通过 error 事件报告。
4. [api_agent.py](../../examples/08-engineering/travel_app/api_agent.py) 在 book_hotel 调用前暂停。写入检查点后退出执行区，Lua 脚本原子比较持有者标识并删除自己的锁。用户确认时重新获取锁。

**运行边界**　本例将执行区的协作式超时设为 20 秒，锁租约为 60 秒，无续租。进程长时间停顿、后台写入或网络分区仍可能让旧执行者在租约过期后继续工作。真实订单需使用业务幂等键，长任务应增加续租、失锁取消和存储端版本校验。超时后先查历史再决定是否重试。会话目录与检查点分开写入，失败时可能留下空会话。

[Compose](../../deploy/cluster/compose.yaml) 默认仅向本机开放 Nginx 的 8080 端口。单台 Nginx 仍是单点，公网部署前需配置 HTTPS、可信代理边界和入口冗余。MongoDB 和 Redis 在内部网络使用单节点、无鉴权配置，适用于本机教学。上线前补齐数据库认证、加密、备份和高可用。演示令牌固定映射到 alice 和 bob，重新生成令牌仍会访问原用户的历史。

## 7. 停止服务

```bash
docker compose down
unset COMPOSE_FILE TRIP_ALICE_TOKEN TRIP_BOB_TOKEN
```

默认保留两个命名卷。下次使用相同 Compose 项目名启动仍可查询已有会话。不要添加 -v，除非明确要清除数据。

参考 [Nginx 上游负载均衡](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)、[Nginx 代理与缓冲](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)、[MongoDBSaver 实现](https://github.com/langchain-ai/langchain-mongodb/blob/main/libs/langgraph-checkpoint-mongodb/langgraph/checkpoint/mongodb/saver.py) 和 [Redis 分布式锁说明](https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/)。

[上一节 8.10](10-deployment.md) · [第八阶段目录](README.md) · [学习路线](../../README.md)
