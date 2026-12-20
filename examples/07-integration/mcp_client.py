"""连接本地天气 MCP Server，注册工具并运行 Deep Agent。"""

import asyncio
import json
import os
import sys
from argparse import ArgumentParser
from contextlib import asynccontextmanager
from itertools import count
from pathlib import Path

from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import StructuredTool, ToolException

SERVER = Path(__file__).with_name("weather_server.py").resolve()


class OfflineModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


@asynccontextmanager
async def local_tools(server=SERVER):
    """仅供本例单工具、串行、单页、纯文本响应使用。"""
    lock = asyncio.Lock()
    proc = await asyncio.create_subprocess_exec(
        sys.executable, str(server), stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE
    )
    ids = count(1)

    async def send(method, params, notify=False):
        msg = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notify:
            msg["id"] = next(ids)
        print("[stdio →]", method, params if method == "tools/call" else "")
        proc.stdin.write((json.dumps(msg) + "\n").encode())
        await proc.stdin.drain()
        if notify:
            return
        data = json.loads(await asyncio.wait_for(proc.stdout.readline(), timeout=5))
        if data["id"] != msg["id"] or "error" in data:
            raise RuntimeError(data)
        return data["result"]

    try:
        info = await send("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                         "clientInfo": {"name": "trip", "version": "1.0"}})
        if info["protocolVersion"] != "2025-11-25":
            raise RuntimeError("协议版本不匹配")
        await send("notifications/initialized", {}, notify=True)
        specs = (await send("tools/list", {}))["tools"]

        def adapt(spec):
            async def invoke(**kwargs):
                async with lock:
                    result = await send("tools/call", {"name": spec["name"], "arguments": kwargs})
                text = result["content"][0]["text"]
                if result.get("isError"):
                    raise ToolException(text)
                return text

            return StructuredTool.from_function(
                coroutine=invoke, name=spec["name"], description=spec["description"],
                args_schema=spec["inputSchema"],
            )

        yield [adapt(spec) for spec in specs]
    finally:
        proc.stdin.close()
        try:
            await asyncio.wait_for(proc.wait(), timeout=2)
        except TimeoutError:
            proc.kill()
            await proc.wait()


async def run(tools, city, live):
    print("[已发现]", [t.name for t in tools])
    weather = next(t for t in tools if t.name == "get_weather")
    if live:
        from dotenv import load_dotenv
        from langchain_openai import ChatOpenAI

        load_dotenv(".env", override=True)
        model = ChatOpenAI(model=os.environ["ARK_MODEL"], api_key=os.environ["ARK_API_KEY"],
                           base_url=os.environ["ARK_BASE_URL"], use_responses_api=True,
                           max_retries=0)
    else:
        call = dict(name=weather.name, args={"city": city}, id="weather-1")
        model = OfflineModel(responses=[AIMessage(content="", tool_calls=[call]),
                                        AIMessage(content="查询完成。")])
    agent = create_deep_agent(model=model, tools=[weather])
    result = await agent.ainvoke({"messages": [("user", f"查询{city}天气")]})
    replies = [m for m in result["messages"] if isinstance(m, ToolMessage) and m.name == weather.name]
    if not replies:
        print("[提示] 本轮模型未调用天气工具")
    for reply in replies:
        print("[ToolMessage]", reply.name, reply.status, reply.text)
    if live:
        print("[模型回答]", result["messages"][-1].text)


async def main(args):
    if args.adapter:
        from langchain.mcp import MCPAdapter

        async with MCPAdapter(SERVER) as adapter:
            await run(await adapter.list_tools(), args.city, args.live)
    else:
        async with local_tools() as tools:
            await run(tools, args.city, args.live)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--city", choices=["杭州", "上海"], default="杭州")
    parser.add_argument("--live", action="store_true", help="调用方舟，可能产生费用")
    parser.add_argument("--adapter", action="store_true", help="使用可选的 langchain[mcp]")
    asyncio.run(main(parser.parse_args()))
