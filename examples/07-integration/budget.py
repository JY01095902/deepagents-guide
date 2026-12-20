"""普通 Python 业务函数，无 MCP 和 Agent 依赖。"""


def calculate_budget(costs: list[int], budget: int) -> str:
    """按整元汇总旅行费用，计算预算余额或超支金额。"""
    if not costs or budget < 0 or any(cost < 0 for cost in costs):
        raise ValueError("费用列表不能为空，费用和预算必须非负")
    total = sum(costs)
    balance = budget - total
    status = f"剩余 {balance} 元" if balance >= 0 else f"超支 {-balance} 元"
    return f"合计 {total} 元，{status}"
