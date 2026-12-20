# 7.6 Agentic RAG

7.5 由程序直接执行 search(question)。现在把检索注册为 search_policy 工具。模型可以直接回答、提出检索词，或看完条款后再搜一次。

```text
用户问题 → 模型 ── 无工具请求 → 回答
           ↑  └── search_policy(query) → 候选条款与出处
           └────────── ToolMessage ←──────────┘
```

## 1. 先单独测试工具

在项目根目录运行 [agentic_rag.py](../../examples/07-integration/agentic_rag.py)。默认直接调用工具，无需新增依赖和 API Key。

```bash
uv run --locked --offline python examples/07-integration/agentic_rag.py "杭州出差住宿费每晚能报多少？"
```

第一条应为 hotel.md / 杭州住宿，每人每晚最高 400 元。默认 text 模式按相邻双字重合数排序，读取 7.5 的同一批虚构制度，适合先看工具返回格式。此步骤没有模型决策。

## 2. 观察方舟模型自主决策

确认项目根目录 .env 已按 2.2 配置 ARK_MODEL、ARK_BASE_URL、ARK_API_KEY。以下命令会把问题及命中的制度原文发送给方舟，可能产生多次模型费用。每条命令开启独立会话。

```bash
uv run --locked python examples/07-integration/agentic_rag.py --live "你好，你能帮我做什么？"
uv run --locked python examples/07-integration/agentic_rag.py --live "按公司制度，杭州出差住一晚花了 460 元，超标多少？"
uv run --locked python examples/07-integration/agentic_rag.py --live "比较杭州和上海的住宿上限，还要交哪些报销材料？"
uv run --locked python examples/07-integration/agentic_rag.py --live "按公司制度，北京酒店每晚能报多少？"
```

| 问题 | 观察重点 |
| --- | --- |
| 问候 | 能否直接回答，检索请求数是否为 0 |
| 杭州 460 元 | 看 query 是否提取城市和住宿；核对上限 400 元、超出 60 元 |
| 两地对比和凭证 | 一次检索可能覆盖全部，也可能分开查；核对杭州 400、上海 500、酒店发票和入住明细 |
| 北京住宿 | 样例没有北京标准，即使召回其他城市，也应说明依据不足 |

看 [检索请求] 的 query 才能知道模型搜了什么。用调用 ID 配对 [检索结果]，确认 status 为 success，并核对原文能否支持 [回答]。日志在运行结束后从消息历史打印，仅统计主助手发出的 search_policy 请求。次数由模型决定。一次请求可以返回三条文档。

## 3. 切换到 7.5 的向量库

已按 [7.5](05-rag-store.md) 安装依赖并完成 build 后运行。第一条直接检索，第二条交给模型决策。

```bash
uv run --locked python examples/07-integration/agentic_rag.py --backend vector "杭州住宿报销"
uv run --locked python examples/07-integration/agentic_rag.py --backend vector --live "按公司制度，去杭州住宾馆花了 460 元一晚，超标多少？"
```

vector 模式复用 BGE 和 Qdrant。未建库或依赖缺失时会提示，不会自动换成文本检索。若同一轮有多个调用，工具用锁串行访问本地数据库目录。

## 4. 对照代码看决策发生在哪里

下面是向量版本的核心逻辑，完整文件另含文本模式、数据库锁和日志。

```python
@tool
def search_policy(query: str) -> str:
    """检索公司差旅制度，包括住宿标准、报销凭证、交通费和伙食补助。"""
    hits = search(query, k=3)
    return "\n".join(f"[{h['source']} / {h['title']}] {h['text']}" for h in hits)

agent = create_deep_agent(model=model, tools=[search_policy], system_prompt=PROMPT)
result = agent.invoke({"messages": [("user", question)]})
```

- question 来自用户，query 来自模型生成的工具参数。没有把整个问题固定传进 search。
- 函数说明帮助模型判断工具用途。系统提示约束引用、适用范围和证据不足时的回答，没有要求调用次数。
- 模型提出工具调用后，ToolNode 执行检索，将原文作为 ToolMessage 放回消息历史。模型据此回答或再次查询。
- 若制度问题没有检索记录却给出了具体金额，应视为缺乏可核实依据。自主检索不保证一定查库。

[上一节 7.5](05-rag-store.md) · [第七阶段目录](README.md) · [下一节 7.7 Sandbox 沙箱](07-sandbox.md)
