# 7.5 RAG 实践｜建立差旅制度知识库

目标是输入“去杭州住宾馆，一晚最多能报多少？”，取回制度原文、出处和相似度。用 [FastEmbed 支持的中文 BGE 模型](https://qdrant.github.io/fastembed/examples/Supported_Models/) 生成 512 维向量，用 [Qdrant 本地模式](https://github.com/qdrant/qdrant-client) 持久化。无需 Docker、方舟 Key 或生成模型。

```text
build   两份 Markdown → 按条款切成 6 块 → BGE 编码 → Qdrant 落盘
search  问题 → 同一个 BGE 编码 → Qdrant 余弦检索 → 前 3 条原文与出处
```

## 1. 看切分结果

在项目根目录执行 [rag_store.py](../../examples/07-integration/rag_store.py)。这一步仅需要 Python 标准库。

```bash
.venv/bin/python examples/07-integration/rag_store.py preview
```

输入为虚构的 [住宿制度](../../examples/07-integration/policies/hotel.md) 和 [费用制度](../../examples/07-integration/policies/expenses.md)。第 4 块应为 hotel.md 的“杭州住宿”，其中写明每人每晚最高 400 元。

load_chunks 按 Markdown 二级标题切分。把城市、金额、单位和适用条件留在同一块，避免切开“每人每晚最高 400 元”。示例要求正文放在二级标题下，首个二级标题前只放文件标题。长章节还需要进一步分段。

## 2. 准备依赖

只在准备运行真实模型时执行。以下命令会安装依赖并更新 pyproject.toml 和 uv.lock。

```bash
uv add fastembed 'qdrant-client>=1.12,<2'
```

想保留项目依赖文件时，可跳过 uv add，在后续 build 和 search 命令中把 uv run --locked 替换成 uv run --with fastembed --with 'qdrant-client>=1.12,<2'。这种方式仍会下载依赖。

## 3. 向量化并保存

```bash
uv run --locked python examples/07-integration/rag_store.py build
```

首次使用需要联网下载模型。预期看到向量形状 6 × 512、第一条向量前四维和已入库数量 6。若模型下载失败，先检查模型托管站点的网络可达性，再重试 build。

代码里有两个关键动作。

```python
vectors = encode([f"{c['title']}\n{c['text']}" for c in chunks])
points = [models.PointStruct(id=i, vector=v, payload=c)
          for i, (v, c) in enumerate(zip(vectors, chunks, strict=True))]
```

- encode 使用 TextEmbedding(model_name="BAAI/bge-small-zh-v1.5")。标题和正文一起编码，来自文件的原文保存在 payload。
- 每个 point 包含 ID、向量、原文及出处。向量字段按 512 维和 COSINE 创建，upsert 写入本地集合。
- 模型缓存在 workspace/07-rag/models，数据库位于 workspace/07-rag/qdrant。两个目录均已忽略版本控制。

## 4. 新进程直接查询

```bash
uv run --locked python examples/07-integration/rag_store.py search "去杭州住宾馆，一晚最多能报多少？"
uv run --locked python examples/07-integration/rag_store.py search "杭州出差打车怎么报销？" -k 2
uv run --locked python examples/07-integration/rag_store.py search "报销酒店费用要交哪些凭证？"
```

search 读取文件校验版本，只对问题做一次编码。Qdrant 返回邻近向量及其 payload。

```python
query = encode([question])[0]
hits = db.query_points(collection_name=name, query=query, limit=k,
                       with_payload=True).points
```

按下表检查候选结果。这里列的是目标条款，具体排名和分数由模型实际计算。

| 测试问题 | 应关注的原文 |
| --- | --- |
| 杭州住宾馆 | hotel.md / 杭州住宿，每人每晚最高 400 元 |
| 杭州打车 | expenses.md / 杭州市内交通，每人每天合计不超过 80 元 |
| 酒店报销凭证 | hotel.md / 住宿报销材料，酒店发票和入住明细 |

## 5. 验证检索边界

- 查询“北京住宿标准是多少？”。样例没有北京制度，近邻检索仍可能返回杭州或上海。核对原文，不能直接把第一条当答案。7.4 的 0.50 分界只适用于手工向量。
- 将杭州标准从 400 改成 450，先运行 search，程序会提示重新建库。再次 build 后核对取回的原文。相同内容重复建库会覆盖相同 ID。内容改变会创建新集合，旧集合保留但不参与当前检索。
- 本地模式下不要让多个进程同时打开同一个数据库目录。7.6 可以把 search(question, k) 包装成 Agent 工具。

[上一节 7.4](04-rag-basics.md) · [第七阶段目录](README.md) · [下一节 7.6 Agentic RAG](06-agentic-rag.md)
