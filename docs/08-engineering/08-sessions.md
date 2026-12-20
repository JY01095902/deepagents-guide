# 8.8 多用户与并发管理

目标是让 Alice 和 Bob 共用一个 Deep Agent。即使都把会话命名为 trip，两人的历史、待审批操作和执行占用标记也各自独立。

**先记住三个边界。** 一个进程可以复用一张编译好的执行图。一次对话对应一份可恢复的状态。同一会话在同一时刻只允许一个写入者。

| 想解决的问题 | 建议阅读 |
| --- | --- |
| 跑通两个用户、查看会话和审批 | 第 1–3 节，已有代码与命令 |
| 请求怎么并发、何时释放名额 | 第 4–5 节，执行流程与测试 |
| 哪些资源能共享、何时回收 | 第 6 节，生命周期与审批时序 |
| 多进程如何共享状态、防止重复执行 | 第 7–8 节，Worker、分布式锁与幂等 |
| 长任务怎么排队、失败如何恢复 | 第 9–10 节，任务队列与上线验证 |

**实现范围**：当前可运行的是单进程 FastAPI、演示令牌、内存检查点和进程内并发控制。后半部分用 MongoDB、Redis 和 RabbitMQ 举例说明多进程设计。图中的服务组合、数据结构、任务接口与伪代码供设计参考，运行本节示例无需部署这些服务。

### 总体架构

```text
Alice / trip        Alice / other         Bob / trip
      └──────────────────┼───────────────────┘
                         ↓
              FastAPI 验证 Bearer Token
                         ↓
          已认证身份 + 客户端名 → 内部会话键
                         │
         ┌───────────────┴────────────────┐
         ↓                                ↓
 GET /threads 等只读请求          /chat、/chat/stream、/resume
 按所有者查询列表和快照             占用会话 → 等执行名额 → 查审批
         │                                ↓
         │                      共享 Deep Agent 执行图
         │                         ├─ 模型和工具
         └──────────→ Checkpointer ←┘
                      ├─ alice:trip
                      ├─ alice:other
                      └─ bob:trip
```

读取历史时拿到的是查询时已保存的快照。执行中的流式文本可能尚未写入该快照。写请求必须走同一个会话检查入口，否则不同路由可能同时推进同一份状态。

## 1. 一条命令运行演示

从项目根目录执行。需要 [8.7 的 FastAPI 环境](07-api.md)，另用 httpx 发送进程内 HTTP 请求。项目环境缺包时可先自行执行 uv add fastapi uvicorn httpx。无需模型密钥或打开服务端口。

```bash
uv run --locked --offline python examples/08-engineering/multi_user.py
```

[演示客户端](../../examples/08-engineering/multi_user.py) 为两人创建临时令牌，用 asyncio.gather 同时发出三个请求，然后尝试跨用户审批。

```text
Alice/trip 示例制度·杭州住宿：上限 400 元，房费 460 元，超出 60 元。
Bob/trip 示例制度·上海住宿：上限 500 元，房费 460 元，超出 0 元。
Alice/other 未找到北京住宿标准，无法核算。
Alice 的会话 ['other', 'trip']
Bob 的会话 ['trip']
Bob 审批 409
Alice 审批 200
```

Bob 即使拿到 Alice 的 interrupt_id，也只能查找自己会话中的中断。Alice 的审批仍可正常提交。模型按 8.7 的固定句式生成工具请求，费用核算、状态读写和 HTTP 路由实际执行。

## 2. 一个 Agent 如何隔离多个用户？

```text
FastAPI 单进程 → 一个编译好的 Agent + 一个 InMemorySaver
  Alice 的令牌 → alice
                 ├─ trip  → alice:trip  → 杭州费用、预订审批
                 └─ other → alice:other → 北京费用
  Bob 的令牌   → bob
                 └─ trip  → bob:trip    → 上海费用
```

[api.py](../../examples/08-engineering/travel_app/api.py) 的每条路由通过 Depends(identify) 取得身份。[sessions.py](../../examples/08-engineering/travel_app/sessions.py) 将服务器确认的用户与客户端会话名组合，传给 LangGraph。

```python
config = {"configurable": {"thread_id": f"{user}:{thread_id}"}}
```

示例使用两个固定用户，外部会话名只允许字母、数字、下划线和连字符。客户端不能通过请求体指定另一个用户。普通对话、SSE、读取历史、恢复审批共用同一映射。历史接口只返回用户消息、助手文本和当前待审批信息。

同一用户复用相同 thread_id 会继续历史，换一个名称会新建会话。只有首次发起聊天才登记会话。该离线模型只看最近的输入，是否保留历史应通过 GET /threads/{thread_id} 验证。

## 3. 手动验证两个用户

以下命令在同一个终端运行，服务在后台监听本机 8008 端口。请使用 create_multi_app，8.7 的 create_app 仍为无鉴权的单用户入口。

```bash
export TRIP_ALICE_TOKEN="$(.venv/bin/python -c 'import secrets; print(secrets.token_hex(24))')"
export TRIP_BOB_TOKEN="$(.venv/bin/python -c 'import secrets; print(secrets.token_hex(24))')"
uv run --locked uvicorn travel_app.api:create_multi_app --factory --app-dir examples/08-engineering --host 127.0.0.1 --port 8008 &
trip_pid=$!
```

看到 Application startup complete 后执行。

```bash
base=http://127.0.0.1:8008
curl -sS "$base/chat" -H "Authorization: Bearer $TRIP_ALICE_TOKEN" \
  -H 'Content-Type: application/json' -d '{"thread_id":"trip","message":"杭州房费460元"}'
curl -sS "$base/chat" -H "Authorization: Bearer $TRIP_BOB_TOKEN" \
  -H 'Content-Type: application/json' -d '{"thread_id":"trip","message":"上海房费460元"}'
curl -sS "$base/threads" -H "Authorization: Bearer $TRIP_ALICE_TOKEN"
curl -sS "$base/threads/trip" -H "Authorization: Bearer $TRIP_ALICE_TOKEN"
curl -sS "$base/threads/trip" -H "Authorization: Bearer $TRIP_BOB_TOKEN"
curl -i "$base/threads"
```

两次历史查询应分别只看到杭州和上海。最后一次未带令牌，应返回 401。8.7 的 /chat/stream 和 /resume 同样需要令牌。审批时使用发起预订的用户、会话和最新中断 ID。

结束练习后关闭本次启动的服务并清除演示令牌。

```bash
kill "$trip_pid"
unset TRIP_ALICE_TOKEN TRIP_BOB_TOKEN
```

## 4. 并发规则如何生效？

调用 Sessions.claim 时先占用 (user, thread_id)，再等待 asyncio.Semaphore(2)。单事件循环里，检查和写入 busy 之间没有 await。finally 在请求完成、异常或取消时清理占用。

| 情况 | 服务行为 |
| --- | --- |
| Alice/trip 与 Bob/trip | 不同键，可同时进入 Agent |
| Alice/trip 与 Alice/other | 同一用户的不同会话，也可以同时执行 |
| Alice/trip 尚未结束，又提交同一会话 | 立即拒绝，避免两次写入同一历史 |
| 两个名额都被占用，第三个会话到达 | 等待空位，超过 5 秒返回 503 |
| 等待人工审批 | 中断返回后释放名额，检查点保留。该会话新消息返回 409，其他会话继续 |
| SSE 已开始响应后遇到冲突 | 客户端读取 error 事件中的 code，不能只检查 HTTP 状态 |

客户端的 gather 负责并发发起，服务端的 await agent.ainvoke 允许等待期间处理其他请求。信号量限制同时占用的会话数，未限制每个 Agent 内部发出的模型或工具请求数。慢速 SSE 客户端也会占用名额。

### 4.1 异步和并发的区别

逐个 await 时，要等上一个请求结束才发出下一个。独立任务可以用 gather 一起调度。下面是 [multi_user.py](../../examples/08-engineering/multi_user.py) 的调用方式。

```python
replies = await asyncio.gather(
    chat(alice, "trip", "杭州房费460元"),
    chat(bob, "trip", "上海房费460元"),
    chat(alice, "other", "北京房费460元"),
)
```

假设每次请求都需要等待模型 3 秒，忽略其他开销，三个请求按图中顺序取得名额。

```text
时间               0        3        6        9 秒
逐个 await         [   A   ][   B   ][   C   ]

gather，两个名额
名额 1             [   A   ][   C   ]
名额 2             [   B   ]
请求 C             [ 等待中 ]→ 获得名额
```

等待网络 I/O 时，事件循环可以运行其他协程。真实的三个 HTTP 客户端各自发请求，FastAPI 路由直接 await agent.ainvoke 即可。同步阻塞调用会拖慢同一事件循环；阻塞 I/O 可考虑线程池，耗时的纯 Python 计算可交给独立进程。前端能否继续输入，还取决于界面交互和同会话写入策略。

### 4.2 为什么既需要 busy 又需要 Semaphore？

```text
写请求 → 会话键已占用？ ── 是 → 409
              │ 否
              ↓
          加入 busy
              ↓
          等全局名额 ── 超过 5 秒 → 移出 busy，返回 503
              ↓
          读取最新中断
              ├─ 普通请求遇到待审批，或恢复 ID 不匹配 → 409
              └─ 允许执行 → 完成 / 中断 / 报错 / 取消
              ↓
       finally 释放已获得的名额，移出 busy
```

busy 保护同一份会话历史，Semaphore 保护当前进程容量。先占会话再等名额，能让排队期间的重复请求立即失败。5 秒只限制等待名额的时间，模型执行超时另行设置，参见 [6.5 执行限制](../06-control/05-execution-limits.md)。信号量没有限制等待者总数，流量高时还需限制排队长度。

### 4.3 同一会话第二条消息怎么办？

例如 A 正在预订，B 紧接着说“取消”。两个任务同时读取旧状态时，B 可能看不到 A 尚未提交的预订。

| 产品策略 | 第二条消息的处理 | 使用条件 |
| --- | --- | --- |
| Reject（本例） | 拒绝并提示当前任务状态 | 客户端可等待或主动重试 |
| Enqueue | 保存消息，上一轮结束后读取最新状态再运行 | 需要按顺序处理；审批中的会话要给恢复指令留入口 |
| Interrupt | 请求取消旧执行，确认停止后再接收新指令 | 旧操作可安全取消；与 6.7 等待审批的 interrupt() 含义不同 |
| Rollback | 从先前检查点创建新分支并继续 | 适合可重放的计算；外部订单仍需另行取消或补偿 |

这些是应用策略。若用户真的要取消订单，客户端收到 409 后还应展示最新订单与审批状态，不能把请求被拒绝显示成取消成功。

## 5. 运行并发测试

```bash
.venv/bin/python -m unittest discover -s examples/08-engineering/tests/integration -t examples/08-engineering -p 'test_sessions.py' -v
```

[集成测试](../../examples/08-engineering/tests/integration/test_sessions.py) 用 asyncio.Event 暂停前两个请求，在两者都进入执行区后检查同会话冲突、第三个请求等待，再释放名额。另测重复对话、历史隔离、跨用户审批和取消释放。缺 FastAPI 时测试会跳过。

## 6. 资源归谁，什么时候释放？

### 6.1 共享执行图，隔离运行数据

[build_app](../../examples/08-engineering/travel_app/api.py) 在应用初始化时调用一次 [build_api_agent](../../examples/08-engineering/travel_app/api_agent.py)。每次请求只组装输入和 config。相同业务配置可以共用一张图。若不同产品有不同的工具权限和中间件组合，可按受控配置构建多张图。

```text
一个 API Worker 进程
├─ 共享对象：执行图、无状态工具、支持并发的模型客户端、连接池
└─ 每次调用：独立输入、运行上下文、日志与追踪标识

持久化数据的逻辑归属（生产设计）
租户 T
└─ 用户 Alice
   ├─ Store 命名空间 (T, Alice, preferences) → 跨会话偏好
   ├─ 会话 trip → Checkpoint 1 → 2 → 3 → 待审批 I1
   │  ├─ 请求 R1：查询房费 → Trace 1
   │  ├─ 请求 R2：发起预订 → Trace 2，产生 I1
   │  └─ 请求 R3：审批恢复 → Trace 3，消费 I1
   └─ 会话 other → 独立历史、工作文件与沙箱
```

| 作用域 | 资源与标识 | 何时创建 | 何时释放或清理 |
| --- | --- | --- | --- |
| 进程 | 编译后的 Agent、模型客户端、数据库连接池、Checkpointer 和 Store 客户端 | Worker 启动时初始化或首次使用时创建 | 停止接收新任务、等待在途任务收尾后关闭客户端和连接池 |
| 用户 | 已认证 user_id、长期偏好、用户配额 | 账号建立或首次写入时 | 凭据过期后重新认证；偏好按用户删除与保留策略清理 |
| 会话 | thread_id、归属记录、Messages、State | 首次对话或显式创建时 | 归档或删除会话时清理；关闭 HTTP 连接不代表删除会话 |
| 检查点 | checkpoint_id、状态和调度信息 | 图执行步骤提交时 | 按历史保留策略清理，不能提前删掉待恢复的检查点 |
| 请求 | request_id、Trace、请求上下文 | 每次 HTTP 请求进入时 | 响应或 SSE 结束后释放运行对象，日志和追踪另设保留期 |
| 执行段 | busy 标记、并发名额、分布式租约 | 申请进入执行区时 | 完成、中断返回、失败或取消时归还；租约另有过期机制 |
| 审批 | interrupt_id、待审动作、审批状态 | 敏感工具调用前 | 批准、拒绝或业务超时后关闭，对已处理 ID 拒绝重复提交 |
| 后台任务 | task_id、重试次数、结果位置 | 接受长任务时 | 成功、失败或取消后保留可查询结果，按期限清理 |
| 沙箱与文件 | 实例 ID、临时目录、导出文件 | 首次用到执行环境时 | 任务结束或空闲超时回收；需要复用的文件先导出并按所有者授权 |

**两个常见错误**：把当前用户写进共享中间件的 self.user 字段，下一个请求可能覆盖它；为每次请求新建 InMemorySaver，下一轮找不到上次历史。将身份放入本次请求的运行上下文，复用存储客户端，同时按所有者和会话隔离数据。

### 6.2 审批跨越两次 HTTP 请求

```text
请求 R2 /chat
  占用会话 → 获取名额 → 模型提出预订 → 保存 Checkpoint 和 I1
  返回 approval_required → 释放名额与占用标记
                          │
          用户考虑 10 分钟（示例）
          保留：会话、检查点、待审批 I1
          释放：HTTP 连接、执行名额、会话执行锁
                          │
请求 R3 /resume
  重新验证用户 → 重新占用会话和名额 → 读取最新 I1
  匹配 → Command(resume=...) → 执行或跳过工具 → 释放资源
  失效 → 409 → 释放资源
```

等待审批时新聊天仍会被拒绝，原因是检查点中有待处理中断。实际预订应设置报价和审批有效期，恢复时再次校验价格与权限。沙箱若已回收，需要从持久化文件恢复，详见 [7.7 沙箱生命周期](../07-integration/07-sandbox.md)。

## 7. 多 Worker 如何共享状态？

### 7.1 从一笔无法恢复的审批开始

[FastAPI 部署说明](https://fastapi.tiangolo.com/deployment/concepts/)介绍了多进程内存边界。假设直接给当前应用启动两个 Uvicorn Worker：

```text
POST /chat   → API Worker 1 → 内存 A 保存 alice:trip 的审批 I1
POST /resume → API Worker 2 → 内存 B 找不到 I1 → 409
```

两个进程各有独立的 Agent、InMemorySaver、threads、busy 和 Semaphore。即使把请求固定转发到同一进程，重启也会丢掉内存状态。只换成共享 Checkpointer 仍可能出现会话列表为空、两个进程同时写入等问题。

### 7.2 推荐的多进程架构

```text
                      负载均衡
                     ↙        ↘
            API Worker 1     API Worker 2
             图实例 A          图实例 B
                     ↘        ↙
                 共享状态与协调服务
                ├─ MongoDB：会话归属、检查点、审批与任务记录
                ├─ Redis：短期租约、并发配额、限流
                └─ 消息队列：待处理任务 ID
                           ↓
                    后台任务 Worker
                    ├─ 执行报表任务
                    └─ 上传文件 → 保存结果位置
```

API Worker 接待 HTTP/SSE，后台任务 Worker 消费队列。两者都可能写入同一会话，必须遵守一致的会话键、权限检查与写入规则。客户端和连接池仍由各进程分别创建，数据库中的记录可共享。

| 需要共享的内容 | 建议索引或键 | 解决的问题 |
| --- | --- | --- |
| 会话目录 | 唯一 (tenant_id, user_id, external_thread_id)，映射到内部会话 ID | 查所有者、列会话、防止同名串线 |
| LangGraph 检查点 | 持久化适配器管理，传入内部会话 ID | 任意 Worker 可以恢复历史和待审批状态 |
| 审批记录 | (内部会话 ID, interrupt_id)，含 status、version、expires_at | 校验审批仍有效，拒绝重复处理 |
| 长期记忆 | (tenant_id, user_id, 记忆类别) | 同用户跨会话读取，隔离其他用户 |
| 任务和产物 | task_id、owner、thread_id、status、artifact_key | 查询进度，校验文件下载权限 |

跨进程持久化可参考第 4.7 节。部署新旧版本并存时，还应保证待恢复线程使用兼容的图和 State 结构。

### 7.3 并发上限怎么计算？

假设有 2 个服务副本，每个副本 4 个 API Worker，每个 Worker 的 Semaphore 为 2。整个系统最多同时占用 2 × 4 × 2 = 16 个本地会话执行名额。每个会话若同时发起 3 个模型请求，瞬时可能有 48 个在途模型调用。数据库连接池也要按进程数估算。

- **会话互斥**保护一份历史，键粒度是会话。
- **用户配额**限制单个用户同时运行多少任务，避免挤占他人的名额。
- **全局配额**按模型供应商或部署统一协调，可配合集中式调度或共享计数器。
- **速率限制**另管每分钟请求数和 Token 数。并发名额无法直接约束每分钟消耗。

## 8. 分布式锁如何防止两个 Worker 同时写？

### 8.1 复现竞态

```text
时间     Worker A                         Worker B
 t1      读取 I1 = pending
 t2                                       读取 I1 = pending
 t3      调用预订工具
 t4                                       再次调用预订工具
```

两边都通过了“当前是否待审批”的检查。要把读取最新状态、验证和提交放到同一套并发控制中。单条记录的状态转换可优先使用数据库条件更新。若操作跨越多个图步骤，还需要协调会话写入者。

### 8.2 短期租约的获取、续期、释放

以 Redis 单实例租约为例。下面是设计伪代码，辅助函数需由存储实现提供原子保证。锁键用经过授权的内部会话 ID，不能按 request_id 加锁，否则两个请求会各自成功。

```python
key = f"lock:thread:{internal_thread_id}"
owner = 每次申请新生成的随机令牌()
if not redis.set(key, owner, nx=True, px=30_000):
    return 冲突或转入等待()
try:
    # 后台定期原子校验 owner 并续期，丢失租约时停止后续写入
    state = 读取最新检查点()
    校验会话归属和中断ID(state)
    推进一次执行并保存进度()
finally:
    原子比较令牌并删除(key, owner)
```

- 获取时一次操作完成“仅键不存在时写入”和“设置过期时间”。30 秒只是示例值。
- 续期可每 10 秒尝试一次，必须确认令牌仍属于自己。长时间等待审批时应释放锁。
- 释放时必须由 Redis 在一次原子操作中比较并删除。分开的 GET 和 DEL 之间可能已有新持有者。
- 若进程崩溃，租约最终过期。若 A 因暂停错过续期，B 可能已获得锁。A 恢复后仍可能尝试写入。关键写入应由存储端检查单调递增的写入代次（fencing token）或数据版本，拒绝过期写入。随机令牌只标识锁属主，不能比较新旧顺序。

具体原子操作与故障转移限制见 [Redis 分布式锁文档](https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/)。若检查点适配器不能校验写入代次，不能假设外围 Redis 租约已消除旧写入，宜采用支持版本校验的持久层或按会话串行调度。

### 8.3 下单还需要业务幂等

对于两个同时到达的批准请求，可以在执行前用 MongoDB 原子条件更新争取处理权。以下只示意审批状态转换，另需验证有效期、身份和当前检查点。

```python
claimed = approvals.update_one(
    {"thread": tid, "interrupt_id": iid, "status": "pending", "version": version},
    {"$set": {"status": "processing", "operation_id": operation_id},
     "$inc": {"version": 1}},
)
if claimed.modified_count != 1:
    return 已处理或状态已变化()
```

[MongoDB 单文档条件更新](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/)只能保护这条审批记录，无法同时保证外部酒店系统的下单结果。为同一笔预订生成稳定的 operation_id，重试时复用它。若预订成功后服务在写回前崩溃，先按业务号查询或对账，再决定是否重试。外部系统不支持去重且结果不明时转人工核实。为卡在 processing 的任务设置超时扫描与恢复流程。

## 9. 任务队列如何管理长任务？

### 9.1 哪些任务应该排队？

| 场景 | 建议处理方式 |
| --- | --- |
| 查询杭州住宿标准 | 在线请求，直接返回或 SSE |
| 等待用户确认酒店订单 | 保存中断后返回，审批时重新进入执行区 |
| 批量生成 100 份差旅报告 | 持久化任务并排队，后台 Worker 分批处理 |
| 多轮修改同一份报表 | 以会话或文件 ID 串行执行，并检查文件版本 |

asyncio.gather 用于并发调度，Semaphore 控制本进程正在执行的数量，asyncio.Queue 能做进程内缓冲。若希望服务重启后任务仍可继续，应把任务记录和待投递消息持久化。

### 9.2 一份 Excel 从提交到下载

下面的 /tasks 是建议接口，当前 FastAPI 示例尚未实现。

```text
前端 POST /tasks + 客户端幂等键
    ↓
API 校验身份 → 保存任务 T1 和待投递事件 → 202 Accepted + task_id
                          ↓
             投递器 → RabbitMQ → 后台 Worker 领取 T1
                                      ↓
                         校验归属、状态、重试次数
                                      ↓
                       按需启动沙箱 → 生成 Excel
                                      ↓
                        上传文件、写回结果、确认消息
前端 GET /tasks/T1 → 检查所有者 → 返回状态与授权下载入口
```

API 可在同一数据库事务内写任务与待投递事件（Outbox），由投递器确认消息进入队列后标记已投递。这样在任务已保存但队列暂不可用时仍能补发。消息中只传任务 ID 等必要信息，Worker 从可信存储加载输入与权限。

### 9.3 状态、失败与恢复

```text
queued → running → succeeded
            ├─ 等待审批 → waiting_approval → 收到决定后重新入队
            ├─ 暂时失败 → retry_wait → queued
            ├─ 永久失败或重试耗尽 → failed → 人工排查
            └─ 已确认取消 → cancelled
```

1. **领取**。原子地从 queued 改为 running，记录执行者、尝试次数和租约。已完成的重复消息直接确认。为失联的 running 任务建立回收策略。
2. **顺序**。同一会话有多个任务时，按会话分组并控制序号。多个消费者即使按顺序领到任务，完成顺序也可能反转。等待审批时先保存恢复信息、确认当前消息并释放 Worker，避免把恢复指令堵在普通消息后面。
3. **重试**。临时故障按退避策略重试，例如 1、2、4 秒并增加随机抖动。参数错误和无权限通常直接失败。重试预算耗尽后进入失败记录或死信队列，明确人工处理入口。
4. **确认**。结果或下一步恢复信息持久化后才确认消息。Worker 若在确认前崩溃，消息可能再次投递，需复用业务幂等键。参考 [RabbitMQ 可靠性指南](https://www.rabbitmq.com/docs/reliability)。
5. **取消与监控**。排队任务可标记取消，运行中任务需在安全点检查取消状态并清理沙箱。监控队列深度、最老任务等待时间、执行时长、重试数和死信量。

## 10. 如何验证设计是否生效？

| 验证场景 | 通过标准 | 本节覆盖 |
| --- | --- | --- |
| Alice 和 Bob 同名会话 | 相互读不到对方消息和审批 | 本地集成测试 |
| 同会话同时提交 | 第二次写入被拒绝 | 本地集成测试 |
| 两个名额都在使用 | 第三个会话等待释放 | 本地集成测试 |
| 执行被取消 | 同一会话能再次取得名额 | 本地集成测试 |
| Worker 1 保存审批，Worker 2 恢复 | 相同身份可读回检查点，重复审批仅处理一次 | 多进程部署后验证 |
| 旧 Worker 在租约失效后恢复 | 旧写入被持久层拒绝 | 分布式部署后验证 |
| 任务结果写回后、消息确认前崩溃 | 重投不会生成第二笔订单 | 队列部署后验证 |

[上一节 8.7](07-api.md) · [第八阶段目录](README.md) · [下一节 8.9 性能与成本优化](09-performance.md)
