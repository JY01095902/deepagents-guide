from collections.abc import Callable

from langchain_core.tools import tool

from .domain import HotelPolicy, excess


def make_hotel_tool(lookup: Callable[[str], HotelPolicy | None]):
    @tool
    def check_hotel(city: str, amount: int) -> str:
        """按城市和每晚实际房费（非负整元）核对单人单晚住宿超标金额。"""
        policy = lookup(city)
        if policy is None:
            return f"未找到{city}住宿标准，无法核算。"
        over = excess(amount, policy.limit)
        return f"{policy.source}：上限 {policy.limit} 元，房费 {amount} 元，超出 {over} 元。"

    return check_hotel
