"""跨进程恢复旅行对话和偏好。默认保存 JSON，可选 --sqlite 或 --mongodb。"""

import json
import os
from argparse import ArgumentParser
from pathlib import Path

from deepagents import create_deep_agent
from langchain_core.messages import AIMessage, messages_from_dict, messages_to_dict
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from context import InspectModel
from store import User, load_preference, namespace

ROOT = Path(__file__).resolve().parents[2] / "workspace" / "04-memory"
USER = User("1001")


def run(action, saver, store, snapshot=None):
    agent = create_deep_agent(
        model=InspectModel(responses=[AIMessage(content="离线占位回复")]),
        context_schema=User, middleware=[load_preference],
        checkpointer=saver, store=store,
    )
    thread = "B" if action == "new" else "A"
    config = {"configurable": {"thread_id": f"{USER.user_id}:{thread}"}}
    history = []
    if action == "save":
        store.put(namespace(USER), "travel", {"text": "喜欢自然风景，希望避开人群。"})
    elif snapshot is not None:
        if not snapshot.exists():
            raise SystemExit("请先执行 save")
        data = json.loads(snapshot.read_text(encoding="utf-8"))
        store.put(namespace(USER), "travel", data["travel"])
        if thread == "A":
            history = messages_from_dict(data["messages"])
    if not store.get(namespace(USER), "travel"):
        raise SystemExit("请先用相同模式执行 save")

    question = {"save": "我想去杭州玩三天。", "resume": "第一天去哪？",
                "new": "帮我安排北京三日游。"}[action]
    print("会话", thread)
    result = agent.invoke({"messages": [*history, ("user", question)]},
                          config=config, context=USER)
    if snapshot is not None and thread == "A":
        data = {"messages": messages_to_dict(result["messages"]),
                "travel": store.get(namespace(USER), "travel").value}
        snapshot.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def run_mongodb(action):
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    uri = os.getenv("MONGODB_URI")
    if not uri:
        raise SystemExit("请先在项目 .env 中设置 MONGODB_URI")
    db = os.getenv("MONGODB_DB") or "deepagents_demo"
    try:
        from langgraph.checkpoint.mongodb import MongoDBSaver
        from langgraph.store.mongodb import MongoDBStore
        from pymongo import MongoClient
    except ModuleNotFoundError as exc:
        raise SystemExit(f"缺少 {exc.name}，请查看 4.7 文档的 MongoDB 依赖步骤。") from exc

    print("MongoDB 数据库", db)
    with MongoClient(uri, serverSelectionTimeoutMS=5000) as client:
        saver = MongoDBSaver(client, db_name=db)
        store = MongoDBStore(collection=client[db]["memories"])
        run(action, saver, store)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["save", "resume", "new"])
    storage = parser.add_mutually_exclusive_group()
    storage.add_argument("--sqlite", action="store_true")
    storage.add_argument("--mongodb", action="store_true")
    args = parser.parse_args()
    if args.mongodb:
        run_mongodb(args.action)
        return
    print("存储目录", ROOT)
    ROOT.mkdir(parents=True, exist_ok=True)
    if not args.sqlite:
        run(args.action, InMemorySaver(), InMemoryStore(), ROOT / "demo.json")
        return
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.store.sqlite import SqliteStore

    with SqliteSaver.from_conn_string(str(ROOT / "threads.db")) as saver, \
         SqliteStore.from_conn_string(str(ROOT / "preferences.db")) as store:
        store.setup()
        run(args.action, saver, store)


if __name__ == "__main__":
    main()
