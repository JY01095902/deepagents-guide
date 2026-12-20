"""两个独立的 Deep Agent 通过同一个 MCP 连接调用预算工具。"""

import asyncio
from argparse import ArgumentParser
from pathlib import Path

from deepagents import create_deep_agent
from langchain_core.messages import AIMessage, ToolMessage

from mcp_client import OfflineModel, local_tools


async def run_agents(tools):
    tool = next(t for t in tools if t.name == "calculate_budget")
    print("[发现]", tool.name, tool.description)
    for role, costs in [("旅行助手", [100, 400, 200, 100]), ("财务助手", [300, 600, 200])]:
        args = {"costs": costs, "budget": 1000}
        call = dict(name=tool.name, args=args, id="budget-1")
        model = OfflineModel(responses=[AIMessage(content="", tool_calls=[call]),
                                        AIMessage(content="核算完成。")])
        agent = create_deep_agent(model=model, tools=[tool])
        question = f"预算 1000 元，费用为 {costs}，是否超支？"
        result = await agent.ainvoke({"messages": [("user", question)]})
        reply = next(m for m in result["messages"] if isinstance(m, ToolMessage))
        if reply.status != "success":
            raise RuntimeError(reply.text)
        print(f"[{role}]", reply.text)


async def main(fastmcp):
    if fastmcp:
        from langchain.mcp import MCPAdapter

        async with MCPAdapter(Path(__file__).resolve().with_name("budget_fastmcp.py")) as adapter:
            await run_agents(await adapter.list_tools())
    else:
        async with local_tools(Path(__file__).resolve().with_name("budget_server.py")) as tools:
            await run_agents(tools)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--fastmcp", action="store_true", help="需已安装 langchain[mcp]")
    asyncio.run(main(parser.parse_args().fastmcp))
