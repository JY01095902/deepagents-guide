"""默认直接测试检索工具。--live 交给方舟模型自主选择是否检索。"""

import os
import re
from argparse import ArgumentParser
from threading import Lock

from deepagents import create_deep_agent
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

from rag_store import load_chunks, search

PROMPT = """你是差旅助手。公司制度相关的结论只依据能支持该结论的条款，
标注文件名和标题。核对适用城市、费用类别和金额单位。
缺少依据时说明缺少哪项信息，不套用其他城市的标准。"""
DB_LOCK = Lock()


def text_search(query):
    """按相邻双字词重合数排序，供没有向量库的环境体验工具调用。"""
    def pairs(text):
        return set(re.findall(r"(?=(\w\w))", text.lower()))

    terms = pairs(query)
    ranked = []
    for chunk in load_chunks():
        score = len(terms & pairs(chunk["title"] + " " + chunk["text"]))
        if score:
            ranked.append((score, chunk))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [chunk for _, chunk in ranked[:3]]


def make_tool(backend):
    @tool
    def search_policy(query: str) -> str:
        """检索公司差旅制度，包括住宿标准、报销凭证、交通费和伙食补助。
        query 是具体检索问题，可包含城市和费用类别。返回候选条款及出处。
        """
        if backend == "vector":
            # 同一轮模型可能并行发出多个请求，本地 Qdrant 需串行打开同一目录。
            with DB_LOCK:
                hits = search(query, k=3)
        else:
            hits = text_search(query)
        return "\n".join(f"[{h['source']} / {h['title']}] {h['text']}" for h in hits) or "未找到相关条款。"

    return search_policy


def run_agent(model, policy, question):
    agent = create_deep_agent(model=model, tools=[policy], system_prompt=PROMPT)
    result = agent.invoke({"messages": [("user", question)]})
    count = 0
    for msg in result["messages"]:
        if isinstance(msg, AIMessage):
            for call in msg.tool_calls:
                if call["name"] == policy.name:
                    count += 1
                    print("[检索请求]", call["id"], call["args"])
        elif isinstance(msg, ToolMessage) and msg.name == policy.name:
            print("[检索结果]", msg.tool_call_id, msg.status, msg.text)
    print("[主助手检索请求数]", count)
    print("[回答]", result["messages"][-1].text)
    return result


def main(args):
    if args.backend == "vector":
        from importlib.util import find_spec
        if not all(find_spec(name) for name in ("fastembed", "qdrant_client")):
            raise SystemExit("请先按 7.5 准备依赖并建库，或使用 --backend text。")
        from rag_store import collection_name, connect
        from contextlib import closing
        with closing(connect()) as db:
            if not db.collection_exists(collection_name(load_chunks())):
                raise SystemExit("请先运行 7.5 的 build 命令。")
    policy = make_tool(args.backend)
    print("[检索方式]", args.backend)
    if not args.live:
        print("[直接测试工具，未调用模型]", policy.invoke({"query": args.question}))
        return

    from dotenv import load_dotenv
    from langchain_openai import ChatOpenAI

    load_dotenv(".env", override=True)
    model = ChatOpenAI(model=os.environ["ARK_MODEL"], api_key=os.environ["ARK_API_KEY"],
                       base_url=os.environ["ARK_BASE_URL"], use_responses_api=True,
                       max_retries=0)
    run_agent(model, policy, args.question)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?", default="杭州出差住宿费每晚能报多少？")
    parser.add_argument("--backend", choices=["text", "vector"], default="text")
    parser.add_argument("--live", action="store_true", help="调用方舟模型，可能产生多次费用")
    main(parser.parse_args())
