"""与 first_agent.py 对照，用同一条预报测试系统提示词。"""

from sys import argv

from deepagents import create_deep_agent
from first_agent import build_model

SYSTEM_PROMPT = """你是出行助手，用中文回答。
只根据用户提供的天气信息给建议，不编造实时预报。
如果没有提供天气状况，只回复“请先提供天气预报。”
如果已提供天气状况，严格按以下两行回答，每行一句：
天气：概括用户提供的天气
建议：给出一条具体的出行建议"""


def main(question: str) -> None:
    agent = create_deep_agent(model=build_model(), system_prompt=SYSTEM_PROMPT)
    result = agent.invoke({"messages": [{"role": "user", "content": question}]})
    print(result["messages"][-1].text)


if __name__ == "__main__":
    main(" ".join(argv[1:]) or "模拟预报：上海明天有大雨。出门要注意什么？")
