"""对比同一个天气助手的完整返回和流式输出。"""

from argparse import ArgumentParser

from langchain_core.messages import AIMessageChunk

from custom_tools import build_agent


def main(mode: str, question: str) -> None:
    agent = build_agent()
    inputs = {"messages": [{"role": "user", "content": question}]}

    if mode == "invoke":
        result = agent.invoke(inputs)
        print(result["messages"][-1].text)
        return

    for chunk, metadata in agent.stream(inputs, stream_mode="messages"):
        if isinstance(chunk, AIMessageChunk) and chunk.text:
            print(chunk.text, end="", flush=True)
    print()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["invoke", "stream"])
    parser.add_argument("question", nargs="?", default="上海雨天步行出门要做哪些准备？请分五点说明。")
    args = parser.parse_args()
    main(args.mode, args.question)
