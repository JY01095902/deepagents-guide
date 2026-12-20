# 8.6 Evaluation 效果评估

同一批住宿问题分别检查工具调用和最终回答。程序可以精确判断房费是不是 460，模型裁判可以判断“没超”和“超出 0 元”是否表达了相同结论。

## 1. 先跑离线评估

在项目根目录执行 [evaluate.py](../../examples/08-engineering/evaluate.py)。默认不读模型密钥，不上传 LangSmith，不调用付费模型。

```bash
uv run --locked --offline python examples/08-engineering/evaluate.py
```

离线模型故意放入两处错误。hz 把 460 元传成 640 元，unknown 直接回答导致漏查北京制度。其他四条按预期执行。此次分数只验证评分器能否识别问题。

```text
工具选择 5/6 参数准确 2/3 完整匹配 4/6
Agent 异常 0
```

打开终端打印的 workspace/08-evals/run-*/results.jsonl。每行对应一个用例，先比较 expected 与 actual，再核对 reference 与 answer。终端的“通过”仅表示工具请求完整匹配。报告包含原始问题和输出，请勿使用真实敏感数据。

## 2. 建立数据集

[hotel.jsonl](../../examples/08-engineering/evals/hotel.jsonl) 每行一个 JSON 对象。以 hz 为例，下面为便于阅读展开的内容。

```json
{
  "id": "hz",
  "question": "杭州出差一晚住了460元，超标多少？",
  "expected": [{"name": "check_hotel", "args": {"city": "杭州", "amount": 460}}],
  "reference": "依据示例制度·杭州住宿，上限400元，超出60元。"
}
```

| ID | 场景 | 验收目标 |
| --- | --- | --- |
| hz | 超标 | 杭州 460 元，上限 400 元，超出 60 元 |
| sh | 别称和中文数字 | 识别上海、460 元，未超标 |
| boundary | 刚好达到上限 | 杭州 400 元，超出 0 元 |
| unknown | 无对应制度 | 查询北京后说明缺少标准 |
| missing | 没提供房费 | 不调用，追问金额 |
| greeting | 问候 | 不调用，直接回应 |

先由人定义期望行为，再收集模型输出。传给被评 Agent 的只有 question。添加用例时 ID 必须唯一，调用顺序和次数要明确。离线演示还需在 fixture 中另写模拟行为，真实模式直接读取新用例。

## 3. 工具调用怎样计分

[scorers.py](../../examples/08-engineering/evals/scorers.py) 从主助手 AIMessage.tool_calls 提取名称和参数，忽略随机调用 ID。此处只评价解析成功的调用请求，不评价工具执行是否成功。

- **工具选择**：名称序列完全相同的用例数 ÷ 全部用例数。空列表对空列表也正确，额外调用算错。
- **参数准确**：在期望调用且工具名称序列正确的用例中，参数也完全一致的比例。3 条符合条件，2 条正确。无符合条件的用例时显示 N/A。
- **完整匹配**：工具名、顺序、次数、参数全部匹配的用例数 ÷ 全部用例数。该规则适用于本节单工具场景。若允许并行工具改变顺序，需要改评分规则。

四个应调用用例中，只有 sh 和 boundary 完全正确。两个无需调用的样本也正确，所以全量为 4/6。Agent 抛异常时记 agent_error，选择和完整匹配都算失败。

## 4. 先用一条问题试真实模型

沿用 2.2 的 ARK_MODEL、ARK_BASE_URL、ARK_API_KEY。以下命令可能产生费用，使用虚构数据。

```bash
# 真实 Agent，只算工具指标
uv run --locked python examples/08-engineering/evaluate.py --live --case hz

# 离线 Agent，真实裁判。检查裁判能否发现 640 元错误
uv run --locked python examples/08-engineering/evaluate.py --judge --case hz

# 真实 Agent 和真实裁判，运行全部用例
uv run --locked python examples/08-engineering/evaluate.py --live --judge
```

每条用例新建 Agent。一次 Agent 执行可能包含多轮模型请求；开启 --judge 后，每个正常返回的用例再请求一次裁判。默认使用同一方舟模型。可加 --judge-model 后接该端点可用的另一个模型 ID，降低同模型自评偏差。

## 5. LLM-as-a-Judge 如何判分

裁判只拿到问题、参考要点与实际回答。工具轨迹由程序独立计分。评分提示在 RUBRIC 中，输出由 Verdict 校验。

| 维度 | 分值 | 关注点 |
| --- | --- | --- |
| accuracy | 0–2 | 金额和结论正确，资料不足时没有编造 |
| coverage | 0–2 | 覆盖必要出处、标准或澄清问题 |
| clarity | 0–1 | 清晰易懂 |

例如错误回答“房费 640 元，超出 240 元”可能得到以下反馈。这是演示数据。

```json
{"accuracy":0,"coverage":1,"clarity":1,"reason":"用户给的是460元，答案使用了640元。"}
```

代码计算总分 2/5。超时、非法 JSON 或越界分值记 judge_error，不当作 0 分。对比均分时同时看有效覆盖数。金额错误即使表达清晰也需要人工复核。

## 6. 比较两个版本

保留第一份 results.jsonl，只改变 Prompt、模型或工具描述中的一项，再用相同用例和裁判重复运行。按 id 对比失败样本和原因，尤其检查“应该追问却擅自调用”和“金额算错但表达流畅”。六条数据适合学习评分流程，无法代表真实流量。扩展评估集时加入脱敏后的真实失败案例，并抽样核对裁判与人工评价。

[测试代码](../../examples/08-engineering/tests/test_evaluation.py) 覆盖预设指标、重复调用、模拟裁判打分、超时与格式错误。

[上一节 8.5](05-testing.md) · [第八阶段目录](README.md) · [下一节 8.7 API 服务化](07-api.md)
