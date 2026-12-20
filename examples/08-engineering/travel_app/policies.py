"""示例制度数据，后续可替换为数据库查询。"""

from .domain import HotelPolicy


def lookup(city: str) -> HotelPolicy | None:
    return {
        "杭州": HotelPolicy(400, "示例制度·杭州住宿"),
        "上海": HotelPolicy(500, "示例制度·上海住宿"),
    }.get(city)
