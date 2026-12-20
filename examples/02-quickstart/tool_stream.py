"""通过 custom 事件上报工具进度，使用本地模拟天气。"""

from langchain_core.messages import AIMessageChunk, ToolMessage
from langchain_core.tools import tool
from langgraph.config import get_stream_writer
from deepagents import create_deep_agent

from custom_tools import FORECASTS
from first_agent import build_model


@tool
def get_weather(city: str) -> str:
    """查询一个城市明天的模拟天气，使用中文城市名。"""
    writer = get_stream_writer()
    writer(f"正在查询{city}的模拟预报")
    forecast = FORECASTS.get(city.strip().removesuffix("市"), "暂无数据")
    writer(f"正在整理{city}的查询结果")
    return f"{city}明天的模拟预报：{forecast}"


def main():
    agent = create_deep_agent(model=build_model(), tools=[get_weather])
    inputs = {"messages": [{"role": "user", "content": "请查询上海明天的模拟预报，给一句出行建议。"}]}
    for mode, data in agent.stream(inputs, stream_mode=["custom", "updates", "messages"]):
        if mode == "custom":
            print("[进度]", data, flush=True)
        elif mode == "updates":
            for msg in (data.get("tools") or {}).get("messages", []):
                if isinstance(msg, ToolMessage):
                    print("[工具结果]", msg.text, flush=True)
        else:
            chunk, _ = data
            if isinstance(chunk, AIMessageChunk) and chunk.text:
                print(chunk.text, end="", flush=True)
    print()


if __name__ == "__main__":
    main()
