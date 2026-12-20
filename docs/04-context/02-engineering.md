# 4.2 Context Engineering 上下文工程

**目标：只改第三天的行程，同时保留全程约束和当天的约定。** 本节用中间件筛选参考资料，观察模型实际收到的内容。

## 1. 对比两次输入

在项目根目录执行 [engineering.py](../../examples/04-context/engineering.py)。无需密钥，离线模型使用占位回复，只验证输入，不生成真实行程建议。

```sh
uv run --locked --offline python examples/04-context/engineering.py
```

找到“按天筛选”下面的两条 human 消息。第一条是程序临时加入的资料，第二条是用户原话。

```text
human: 参考资料：
全程同行者使用轮椅，活动地点需有无障碍通道。
第3天：上海，外滩，下午三点已约朋友
human: 第3天下雨，换成室内活动，保留已有约定。
```

| 检查项 | 完整行程 | 按天筛选 |
| --- | --- | --- |
| 传给模型的行程 | 5 天 | 第 3 天 |
| 无障碍要求和下午三点的约定 | 保留 | 保留 |
| 原始行程 | 5 天 | 5 天 |
| 最终 State.messages | human、ai | human、ai |

只保留“上海，外滩”会漏掉时间和无障碍要求。判断筛选是否合理时，先检查模型还有没有足够信息满足约束。

## 2. 看资料如何进入模型

```mermaid
flowchart TD
    A["应用传入 Trip：五天行程、全程约束、目标日期"] --> B["select_context 中间件"]
    B --> C["保留全程约束与目标日的行程"]
    C --> D["临时参考消息"]
    E["State.messages 中的用户问题"] --> F["本次模型请求"]
    D --> F
    F --> G["模型回复"]
    G --> H["State.messages：用户问题和回复"]
```

在脚本中找到三处代码：

1. `agent.invoke(..., context=trip)` 将数据交给程序。这里的运行时 context 供代码读取，不会自动变成模型消息。
2. `@wrap_model_call` 在每次模型调用时读取 `request.runtime.context`，选择要传入的行程。
3. `handler(request.override(messages=[reference, *request.messages]))` 将资料临时放到消息列表前面，保留原始消息。最终历史中没有多出这条参考消息。

## 3. 换一天验证

```sh
uv run --locked --offline python examples/04-context/engineering.py --day 4
```

筛选结果应变为“第4天：杭州，西湖”，无障碍要求仍然保留，第三天的朋友约定不再出现。目标日来自命令行参数，示例没有让模型解析日期。

## 4. 什么时候需要多选一些资料？

如果用户想把第三天和第四天对调，就要同时提供两天的安排。如果还涉及跨城交通，应补充相关车次和住宿。选取范围随任务变化。

下一节 4.3 将处理另一个问题：相关资料已经选好了，但仍然太长，怎样压缩它？

[上一节 · Context](01-context.md) · [第四阶段目录](README.md) · [下一节 · 上下文压缩](03-summarization.md)
