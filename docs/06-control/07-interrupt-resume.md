# 6.7 Interrupt & Resume

**恢复时，LangGraph 从被中断节点的开头重新执行。** 已完成的上游节点可以复用检查点中的结果。用酒店审批验证这一点。

## 1. 观察两次调用

在项目根目录执行 [interrupt_resume.py](../../examples/06-control/interrupt_resume.py)。本节直接使用 LangGraph，省去模型和审批中间件。无需 API Key。

```bash
uv run --locked --offline python examples/06-control/interrupt_resume.py
```

先看暂停日志，再输入 y 并回车。重新运行输入 n 可测试拒绝。

```text
[prepare] 生成草稿
[review] 进入节点
[中断请求] {'question': '确认预订吗？', 'order': '杭州酒店 2 晚'}
[已保存状态] {'city': '杭州', 'order': '杭州酒店 2 晚'}
[待执行节点] ('review',)
[待处理写入] ['__interrupt__']
批准 y / 拒绝 n：y
[review] 进入节点
[review] interrupt 返回 True
[finish] 模拟预订成功
[待执行节点] ()
```

数一下日志。prepare 执行一次，review 进入两次，finish 执行一次。输入 n 时 interrupt 返回 False，finish 打印“已取消”。

## 2. 同一行代码为什么有两种表现？

```python
def review(state: State):
    print("[review] 进入节点")
    approved = interrupt({"question": "确认预订吗？", "order": state["order"]})
    print("[review] interrupt 返回", approved)
    return {"approved": approved}
```

```text
第一次 graph.invoke({"city": "杭州"}, config)
  prepare → 保存草稿 → review 从头进入
                          ↓
                   interrupt 没有答案
                          ↓
              抛出 GraphInterrupt → 框架记录中断并返回
                                         ↓
                               应用展示问题，收集输入

第二次 graph.invoke(Command(resume=True), config)
  读取同一线程的检查点 → review 从头进入
                          ↓
                   interrupt 返回 True
                          ↓
                 提交 approved → finish → END
```

第一次 invoke 已结束。示例里的 input() 在图外等待。网页应用可以在第一次 HTTP 请求中返回审批问题，收到下一次请求后再恢复。

## 3. 查看保存的执行现场

```python
snapshot = graph.get_state(config)
print(snapshot.values)
print(snapshot.next)
saved = saver.get_tuple(config)
print(saved.pending_writes)
```

| 观察位置 | 本例看到的内容 | 含义 |
| --- | --- | --- |
| snapshot.values | city、order | prepare 已提交的业务状态 |
| snapshot.next | ('review',) | 框架根据检查点和任务记录推算出的下一步 |
| saved.pending_writes | 含 __interrupt__ 的任务写入 | 关联当前检查点的待审批请求 |
| 恢复后的 snapshot.next | () | 没有后续节点 |

检查点还包含通道版本等调度信息。Python 调用栈和局部变量不会被保存。暂停时 review 尚未返回，所以 values 中还没有 approved。

## 4. 跟踪本地源码

以下行号对应项目中的 LangGraph 1.3.5，路径相对 .venv/lib/python3.12/site-packages/。在编辑器中打开对应文件，按顺序查看。

| 阶段 | 文件与行号 | 观察重点 |
| --- | --- | --- |
| 6.6 的入口 | langchain/agents/middleware/human_in_the_loop.py:818 | 批量审批调用 interrupt(hitl_request)，恢复后读取 decisions |
| 保存已完成步骤 | langgraph/pregel/_loop.py:808 | 执行步结束时调用 _put_checkpoint，保存进度 |
| 请求暂停 | langgraph/types.py:1094–1116 | 按任务内的调用序号查找恢复值；没有值时抛出 GraphInterrupt |
| 记录中断 | langgraph/pregel/_runner.py:599–605 | 把 INTERRUPT 和已有的 RESUME 写入关联到任务 ID |
| 返回调用方 | langgraph/pregel/_loop.py:1607–1641 | 顶层执行循环处理 GraphInterrupt，调用方取得中断信息 |
| 重新加载 | langgraph/pregel/_loop.py:1912–1963 | 通过 get_tuple 加载检查点与 pending_writes |
| 传入答案 | langgraph/pregel/_io.py:56–75、pregel/_loop.py:1113 | 本例的单个布尔值由 map_command 转为 RESUME 写入 |
| 匹配答案 | langgraph/pregel/_algo.py:1290 起、types.py:1094–1109 | 恢复任务的临时数据，按序号取出答案并返回 |

可将 interrupt 的核心逻辑简化成以下伪代码。

```python
index = 当前任务中的中断序号()
if 已有历史答案(index):
    return 历史答案(index)
if 本次提交了答案():
    记录答案()
    return 本次答案
raise GraphInterrupt(...)
```

同一节点有多次 interrupt 时，保持调用顺序稳定。比如先问城市，再问晚数。第二次恢复时，第一个 interrupt 会重放之前的城市答案，第二个才读取新晚数。

## 5. 回到 6.6 的酒店审批

6.6 由中间件构造审批问题，恢复值为包含 decisions 的字典。本节直接在 review 里调用 interrupt，约定恢复值为布尔值。两种方式都需要相同线程以及能够读到原检查点的存储。

- 把扣款、发邮件等操作放在审批通过后的独立节点，并用业务订单号防止重试时重复执行。
- 避免用宽泛的 try/except 吞掉 interrupt 抛出的中断信号。
- 本例使用 InMemorySaver，退出进程后记录会丢失。跨进程恢复需使用 4.7 的持久化方案，并保持图结构兼容。

[上一节 6.6](06-human-in-the-loop.md) · [第六阶段目录](README.md) · [下一节 6.8 综合实践](08-controlled-trip.md)
