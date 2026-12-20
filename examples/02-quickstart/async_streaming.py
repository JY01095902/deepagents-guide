"""对比同一个天气助手的异步完整返回和异步流式输出。"""

import asyncio
from argparse import ArgumentParser

from langchain_core.messages import AIMessageChunk

from custom_tools import build_agent


async def main(mode: str, question: str) -> None:
    agent = build_agent()
    inputs = {"messages": [{"role": "user", "content": question}]}

    if mode == "ainvoke":
        result = await agent.ainvoke(inputs)
        print(result["messages"][-1].text)
        return

    async for chunk, metadata in agent.astream(inputs, stream_mode="messages"):
        if isinstance(chunk, AIMessageChunk) and chunk.text:
            print(chunk.text, end="", flush=True)
    print()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["ainvoke", "astream"])
    parser.add_argument("question", nargs="?", default="上海雨天步行出门要做哪些准备？请分五点说明。")
    args = parser.parse_args()
    asyncio.run(main(args.mode, args.question))
