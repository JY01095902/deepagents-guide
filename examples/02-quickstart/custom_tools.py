"""用模拟预报练习自定义工具，不请求天气服务。"""

from sys import argv

from deepagents import create_deep_agent
from langchain_core.tools import tool

from first_agent import build_model

FORECASTS = {"上海": "大雨，18°C", "北京": "晴，26°C"}


@tool
def get_weather(city: str) -> str:
    """查询一个城市明天的模拟天气。city 传中文城市名，例如上海。"""
    print(f"[调用] get_weather(city={city!r})")
    name = city.strip().removesuffix("市")
    forecast = FORECASTS.get(name, "暂无数据")
    result = f"{name}明天的模拟预报：{forecast}"
    print(f"[返回] {result}")
    return result


def build_agent():
    return create_deep_agent(
        model=build_model(),
        tools=[get_weather],
        system_prompt=(
            "你是出行助手。"
            "缺少城市时先追问。注明预报是模拟数据，并根据结果给出简短建议。"
            "暂无数据时直接说明，不猜测天气。"
        ),
    )


def main(question: str) -> None:
    result = build_agent().invoke({"messages": [{"role": "user", "content": question}]})
    print("[回答]", result["messages"][-1].text)


if __name__ == "__main__":
    if argv[1:2] == ["--offline"]:
        get_weather.invoke({"city": " ".join(argv[2:]) or "上海"})
    else:
        main(" ".join(argv[1:]) or "明天去上海需要带伞吗？")
