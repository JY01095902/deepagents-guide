"""使用火山方舟运行一次 Deep Agent。"""

import os
from pathlib import Path
from sys import argv

from deepagents import create_deep_agent
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI


def build_model() -> ChatOpenAI:
    load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=True)
    for key in ("ARK_API_KEY", "ARK_BASE_URL", "ARK_MODEL"):
        if not os.getenv(key):
            raise SystemExit(f"请在项目根目录的 .env 中填写 {key}")

    return ChatOpenAI(
        api_key=os.environ["ARK_API_KEY"],
        base_url=os.environ["ARK_BASE_URL"],
        model=os.environ["ARK_MODEL"],
        use_responses_api=True,
        max_retries=0,
    )


def main(question: str) -> None:
    agent = create_deep_agent(model=build_model())
    result = agent.invoke({"messages": [{"role": "user", "content": question}]})
    print(result["messages"][-1].text)


if __name__ == "__main__":
    main(" ".join(argv[1:]) or "根据这条模拟预报给一句出行建议：上海明天有大雨。")
