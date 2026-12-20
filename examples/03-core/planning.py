"""让方舟模型自主决定是否使用任务清单。运行可能产生模型费用。"""

import os
from argparse import ArgumentParser
from pathlib import Path

from deepagents import create_deep_agent
from dotenv import load_dotenv
from langchain.agents.middleware import TodoListMiddleware
from langchain_core.messages import AIMessage, ToolMessage
from langchain_openai import ChatOpenAI

from weather_tool import get_weather


def live_model():
    load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=True)
    return ChatOpenAI(model=os.environ["ARK_MODEL"], base_url=os.environ["ARK_BASE_URL"],
                      api_key=os.environ["ARK_API_KEY"], use_responses_api=True, max_retries=0)


def main(question: str) -> None:
    agent = create_deep_agent(
        model=live_model(),
        middleware=[TodoListMiddleware()],
        tools=[get_weather],
    )
    previous = None
    seen = set()
    requested = False
    for state in agent.stream({"messages": [("user", question)]}, stream_mode="values"):
        todos = state.get("todos")
        if todos and todos != previous:
            print("\n[计划]", flush=True)
            for item in todos:
                print(item["status"], item["content"], flush=True)
            previous = todos
        for msg in state["messages"]:
            if msg.id in seen:
                continue
            seen.add(msg.id)
            if isinstance(msg, AIMessage):
                for call in msg.tool_calls:
                    print("[工具请求]", call["name"], flush=True)
                    if call["name"] == "write_todos":
                        requested = True
                for call in msg.invalid_tool_calls:
                    print("[调用格式异常]", call.get("name"), flush=True)
            elif isinstance(msg, ToolMessage):
                if msg.status == "error":
                    print("[工具错误]", msg.name, msg.text, flush=True)
                elif msg.name == "get_weather":
                    print("[天气]", msg.text, flush=True)
    if previous is None:
        if requested:
            print("[计划] 已请求 write_todos，但未观察到非空清单。")
        else:
            print("[计划] 主智能体未发出可识别的 write_todos 请求。")
    print("\n[回答]", state["messages"][-1].text)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("question", help="用引号包住你的旅行需求")
    main(parser.parse_args().question)
