"""业务规则：单人单晚，金额使用整元。"""


from dataclasses import dataclass


@dataclass(frozen=True)
class HotelPolicy:
    limit: int
    source: str


def excess(amount: int, limit: int) -> int:
    if amount < 0 or limit < 0:
        raise ValueError("房费和上限不能为负数")
    return max(0, amount - limit)
