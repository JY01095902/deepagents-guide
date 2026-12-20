"""7.5 用中文 BGE 和本地 Qdrant 构建、查询差旅制度知识库。"""

import hashlib
import json
import re
from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "policies"
ROOT = HERE.parents[1] / "workspace" / "07-rag"
MODEL = "BAAI/bge-small-zh-v1.5"
DIM = 512


def load_chunks(folder=DATA):
    chunks = []
    for path in sorted(folder.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        sections = re.split(r"^##[ \t]+", text, flags=re.MULTILINE)
        if len(sections) < 2:
            raise ValueError(f"{path.name} 缺少二级标题")
        for section in sections[1:]:
            title, _, body = section.partition("\n")
            if not title.strip() or not body.strip():
                raise ValueError(f"{path.name} 标题或正文为空")
            chunks.append({"source": path.name, "title": title.strip(), "text": body.strip()})
    if not chunks:
        raise ValueError(f"{folder} 没有可用条款")
    return chunks


def collection_name(chunks):
    data = json.dumps([MODEL, DIM, chunks], ensure_ascii=False).encode()
    return "policies_" + hashlib.sha256(data).hexdigest()[:16]


def connect():
    try:
        from qdrant_client import QdrantClient
    except ModuleNotFoundError as exc:
        raise SystemExit("请先按 7.5 文档准备 fastembed 和 qdrant-client。") from exc
    ROOT.mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=str(ROOT / "qdrant"))


def encode(texts):
    from fastembed import TextEmbedding

    model = TextEmbedding(model_name=MODEL, cache_dir=str(ROOT / "models"))
    vectors = [v.tolist() for v in model.embed(texts)]
    if len(vectors) != len(texts) or any(len(v) != DIM for v in vectors):
        raise ValueError("模型返回的向量数量或维度不符")
    return vectors


def build(chunks):
    with closing(connect()) as db:
        from qdrant_client import models

        name = collection_name(chunks)
        vectors = encode([f"{c['title']}\n{c['text']}" for c in chunks])
        print(f"[向量] {len(vectors)} × {DIM}", vectors[0][:4], "…")
        if not db.collection_exists(name):
            db.create_collection(collection_name=name, vectors_config=models.VectorParams(
                size=DIM, distance=models.Distance.COSINE))
        points = [models.PointStruct(id=i, vector=v, payload=c)
                  for i, (v, c) in enumerate(zip(vectors, chunks, strict=True))]
        db.upsert(collection_name=name, points=points, wait=True)
        print("[已入库]", db.count(collection_name=name, exact=True).count, name)


def search(question, k=3):
    name = collection_name(load_chunks())
    with closing(connect()) as db:
        if not db.collection_exists(name):
            raise SystemExit("当前制度尚未建库或已修改，请先运行 build。")
        query = encode([question])[0]
        hits = db.query_points(collection_name=name, query=query, limit=k,
                               with_payload=True).points
        return [{"score": hit.score, **hit.payload} for hit in hits]


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    commands.add_parser("preview")
    commands.add_parser("build")
    query = commands.add_parser("search")
    query.add_argument("question")
    query.add_argument("-k", type=int, choices=range(1, 7), default=3)
    args = parser.parse_args()
    if args.mode == "preview":
        for i, chunk in enumerate(load_chunks(), 1):
            print(i, chunk["source"], chunk["title"], chunk["text"])
    elif args.mode == "build":
        build(load_chunks())
    else:
        for rank, hit in enumerate(search(args.question, args.k), 1):
            print(f"{rank}. {hit['score']:.4f} {hit['source']} / {hit['title']}\n{hit['text']}")
