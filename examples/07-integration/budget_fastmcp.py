"""可选的 FastMCP 实现，与教学版复用同一个普通函数。"""

from fastmcp import FastMCP

from budget import calculate_budget

mcp = FastMCP("travel-budget")
mcp.tool(calculate_budget)

if __name__ == "__main__":
    mcp.run(transport="stdio")
