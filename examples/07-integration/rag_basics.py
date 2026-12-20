"""用可读的教学向量演示检索，所有制度均为虚构。"""

import json
import math
import sqlite3
from argparse import ArgumentParser
from contextlib import closing

RULES = [
    ("第1条", "杭州住宿费上限为每人每晚 400 元。"),
    ("第2条", "上海住宿费上限为每人每晚 500 元。"),
    ("第3条", "杭州市内交通费上限为每人每天 80 元。"),
    ("第4条", "杭州伙食补助为每人每天 100 元。"),
]
# 明确写出的同义词仅用于教学，真实嵌入模型会从训练数据中学习表示。
FEATURES = {
    "杭州": ("杭州",),
    "上海": ("上海",),
    "住宿": ("住宿", "酒店", "宾馆", "旅馆"),
    "交通": ("交通", "打车", "出租车", "地铁"),
    "餐饮": ("伙食", "吃饭", "餐补", "餐饮"),
}


def embed(text):
    return [int(any(word in text for word in words)) for words in FEATURES.values()]


def cosine(left, right):
    a, b = json.loads(left), json.loads(right)
    norm = math.hypot(*a) * math.hypot(*b)
    return sum(x * y for x, y in zip(a, b, strict=True)) / norm if norm else 0.0


def main(question):
    print("[维度]", list(FEATURES))
    with closing(sqlite3.connect(":memory:")) as db:
        db.create_function("cosine", 2, cosine)
        db.execute("CREATE TABLE rules(source TEXT, content TEXT, vector TEXT)")
        for source, content in RULES:
            vector = embed(content)
            print("[入库]", source, vector, content)
            db.execute("INSERT INTO rules VALUES (?, ?, ?)", (source, content, json.dumps(vector)))

        query = embed(question)
        print("[问题]", question, query)
        if sum(query[:2]) != 1 or sum(query[2:]) != 1:
            print("[提示] 请指定一个城市和一类费用，例如“杭州打车能报多少？”")
            return
        hits = db.execute("""
            SELECT source, content, cosine(vector, ?) AS score FROM rules
            ORDER BY score DESC, source LIMIT 3
        """, (json.dumps(query),)).fetchall()
        for source, content, score in hits:
            print(f"[Top 3] {score:.2f} {source} {content}")
        # 二值向量中只匹配城市或类别得 0.5 分，避免用别的城市或类别回答。
        source, content, score = hits[0]
        if score <= 0.5:
            print("[提示] 没有同时匹配城市和费用类别的条款。")
            return
        print(f"[交给模型的上下文] 《示例差旅制度》{source} {content}")
        return source


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?", default="杭州出差住酒店，每晚能报多少？")
    main(parser.parse_args().question)
