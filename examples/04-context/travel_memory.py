"""有记忆的旅行助手。默认离线观察上下文，--live 调用方舟。"""

import json
import os
from argparse import ArgumentParser
from contextlib import contextmanager
from pathlib import Path

from deepagents import create_deep_agent
from deepagents.backends.utils import create_file_data
from dotenv import load_dotenv
from langchain_core.messages import AIMessage, messages_from_dict, messages_to_dict
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from context import InspectModel
from persistence import ROOT
from store import User, load_preference, namespace

RULES = Path(__file__).parent / "memory" / "rules.md"


@contextmanager
def storage(args, scope):
    if args.mongodb:
        from langgraph.checkpoint.mongodb import MongoDBSaver
        from langgraph.store.mongodb import MongoDBStore
        from pymongo import MongoClient

        db = os.getenv("MONGODB_DB") or "deepagents_demo"
        with MongoClient(os.environ["MONGODB_URI"], serverSelectionTimeoutMS=5000) as client:
            saver = MongoDBSaver(client, db_name=db,
                                 checkpoint_collection_name=f"{scope}_checkpoints",
                                 writes_collection_name=f"{scope}_writes")
            yield saver, MongoDBStore(collection=client[db][f"{scope}_memories"]), None
    else:
        folder = ROOT / scope / args.user
        folder.mkdir(parents=True, exist_ok=True)
        yield InMemorySaver(), InMemoryStore(), folder


def run(args, model, saver, store, folder):
    user = User(args.user)
    config = {"configurable": {"thread_id": f"{args.user}:{args.thread}"}}
    history = []
    if folder:
        prefs = folder / "preference.json"
        chat = folder / f"chat-{args.thread}.json"
        if chat.exists():
            history = messages_from_dict(json.loads(chat.read_text(encoding="utf-8")))
        if prefs.exists():
            store.put(namespace(user), "travel", json.loads(prefs.read_text(encoding="utf-8")))
    if args.remember:
        value = {"text": args.remember}
        store.put(namespace(user), "travel", value)
        if folder:
            prefs.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    agent = create_deep_agent(
        model=model, store=store, checkpointer=saver,
        context_schema=User, middleware=[load_preference],
        memory=["/rules.md"], system_prompt="你是旅行助手。结合当前目的地和用户偏好安排活动。",
    )
    inputs = {"messages": [*history, ("user", args.question)]}
    if folder or not agent.get_state(config).values:
        inputs["files"] = {"/rules.md": create_file_data(RULES.read_text(encoding="utf-8"))}
    result = agent.invoke(inputs, config=config, context=user)
    if folder:
        chat.write_text(json.dumps(messages_to_dict(result["messages"]), ensure_ascii=False),
                        encoding="utf-8")
    if args.live:
        print(result["messages"][-1].text)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--thread", required=True)
    parser.add_argument("--user", default="1001")
    parser.add_argument("--remember", help="覆盖当前用户的旅行偏好")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--mongodb", action="store_true")
    args = parser.parse_args()
    if not all(name.isalnum() for name in (args.user, args.thread)):
        parser.error("用户和会话标识仅允许字母或数字")
    if args.live or args.mongodb:
        load_dotenv(ROOT.parents[1] / ".env")
    if args.live:
        model = ChatOpenAI(model=os.environ["ARK_MODEL"], api_key=os.environ["ARK_API_KEY"],
                           base_url=os.environ["ARK_BASE_URL"], use_responses_api=True)
    else:
        model = InspectModel(responses=[AIMessage(content="离线占位回复")])
    scope = "trip_live" if args.live else "trip_demo"
    with storage(args, scope) as (saver, store, folder):
        run(args, model, saver, store, folder)


if __name__ == "__main__":
    main()
