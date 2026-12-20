"""两个专业子智能体。默认离线，--live 由方舟模型自主决策。"""

import os
from argparse import ArgumentParser
from pathlib import Path

from deepagents import create_deep_agent
from dotenv import load_dotenv
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

from architecture import DemoModel, get_weather, scripted

QUESTION = "上海明天适合散步吗？请给一个室内备选景点。"


@tool
def get_attractions(city: str) -> str:
    """查询明天可考虑的示例景点，只有上海的模拟数据。"""
    return "上海博物馆（室内）、外滩（户外）" if city.strip().removesuffix("市") == "上海" else "暂无数据"


def offline_models():
    replies = []
    for role, goal in [("weather", "判断上海明天是否适合散步。"),
                       ("attractions", "推荐一个上海室内景点。")]:
        args = {"subagent_type": role, "description": goal}
        replies.append(AIMessage(content="", tool_calls=[dict(name="task", args=args, id=role)]))
    replies.append(AIMessage(content="模拟预报有大雨，建议改去上海博物馆，出发前请核实开放时间。"))
    return (
        DemoModel(name="主助手", responses=replies),
        scripted("天气助手", "get_weather", {"city": "上海"}, "上海明天大雨，不宜散步。"),
        scripted("景点助手", "get_attractions", {"city": "上海"}, "室内备选：上海博物馆。"),
    )


def build_team(model, weather_model, attraction_model):
    weather = {
        "name": "weather",
        "description": "查询上海明天的模拟天气，评估户外活动风险。",
        "system_prompt": "根据天气工具的结果，返回天气和散步建议。",
        "tools": [get_weather],
        "model": weather_model,
    }
    attractions = {
        "name": "attractions",
        "description": "按室内或户外需求筛选上海景点。",
        "system_prompt": "根据景点工具的结果推荐一个地点，不猜测开放时间。",
        "tools": [get_attractions],
        "model": attraction_model,
    }
    return create_deep_agent(
        model=model, subagents=[weather, attractions],
        system_prompt="你是旅行助手，按需协调专业助手，注明资料为模拟数据。",
    )


def main(live, question=QUESTION):
    if live:
        load_dotenv(Path(__file__).resolve().parents[2] / ".env")
        model = ChatOpenAI(model=os.environ["ARK_MODEL"], api_key=os.environ["ARK_API_KEY"],
                           base_url=os.environ["ARK_BASE_URL"], use_responses_api=True)
        weather_model = attraction_model = model
    else:
        model, weather_model, attraction_model = offline_models()

    agent = build_team(model, weather_model, attraction_model)
    result = agent.invoke({"messages": [("user", question)]})
    for msg in result["messages"]:
        if isinstance(msg, AIMessage):
            for call in msg.tool_calls:
                if call["name"] == "task":
                    print("[委派]", call["id"], call["args"])
        elif isinstance(msg, ToolMessage) and msg.name == "task":
            print("[返回]", msg.tool_call_id, msg.text)
    print("[最终回答]", result["messages"][-1].text)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="调用方舟，可能产生多次模型费用")
    parser.add_argument("--question", help="为真实模型指定问题")
    args = parser.parse_args()
    if args.question and not args.live:
        parser.error("--question 仅适用于 --live")
    main(args.live, args.question or QUESTION)
