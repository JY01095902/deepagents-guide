"""离线测量两个 task 的执行区间。只模拟模型响应，不访问外部服务。"""

import asyncio
import time
from argparse import ArgumentParser

from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage


class TimedModel(FakeMessagesListChatModel):
    start: float
    delay: float = 0

    def bind_tools(self, tools, **kwargs):
        return self

    def log(self, event):
        print(f"{time.perf_counter() - self.start:.2f}s  {self.name} {event}", flush=True)

    def _generate(self, messages, **kwargs):
        if self.delay:
            self.log("开始")
            time.sleep(self.delay)
            self.log("结束")
        return super()._generate(messages, **kwargs)

    async def _agenerate(self, messages, **kwargs):
        if self.delay:
            self.log("开始")
            await asyncio.sleep(self.delay)
            self.log("结束")
        return super()._generate(messages, **kwargs)


def build_team(mode):
    start = time.perf_counter()
    roles = [
        ("weather", "查询上海天气", 0.8, "模拟预报：大雨"),
        ("places", "推荐上海室内景点", 0.5, "室内景点：上海博物馆"),
    ]
    calls, children = [], []
    for name, goal, delay, reply in roles:
        args = {"subagent_type": name, "description": goal}
        calls.append(dict(name="task", args=args, id=f"call-{name}"))
        children.append(dict(name=name, description=goal, system_prompt=goal,
                             model=TimedModel(name=name, start=start, delay=delay,
                                              responses=[AIMessage(content=reply)])))

    # 串行时分两轮发出，其他模式在同一条 AIMessage 中发出。
    batches = [[call] for call in calls] if mode == "serial" else [calls]
    replies = [AIMessage(content="", tool_calls=batch) for batch in batches]
    replies.append(AIMessage(content="模拟预报有雨，建议去上海博物馆。"))
    parent = TimedModel(name="主助手", start=start, responses=replies)
    return create_deep_agent(model=parent, subagents=children), start


def run(mode, limit):
    print(f"\n=== {mode}，并发上限 {limit} ===")
    agent, start = build_team(mode)
    inputs = {"messages": [("user", "上海明天天气如何？推荐一个室内景点。")]}
    config = {"max_concurrency": limit}
    if mode == "async":
        result = asyncio.run(agent.ainvoke(inputs, config=config))
    else:
        result = agent.invoke(inputs, config=config)
    elapsed = time.perf_counter() - start
    for msg in result["messages"]:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            print("同一轮请求：", [call["id"] for call in msg.tool_calls])
        elif isinstance(msg, ToolMessage):
            print("回执：", msg.tool_call_id, msg.text)
    print(f"{elapsed:.2f}s  主助手：{result['messages'][-1].text}")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, choices=[1, 2], default=2)
    args = parser.parse_args()
    for mode in ("serial", "sync", "async"):
        run(mode, args.limit)
