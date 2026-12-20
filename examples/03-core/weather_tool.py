"""离线演示工具入参校验、无数据和超时。"""

from langchain_core.tools import ToolException, tool
from pydantic import BaseModel, Field, field_validator

FORECASTS = {
    "北京": ["晴", "多云", "阴", "晴", "晴"],
    "上海": ["大雨", "小雨", "阴", "多云", "晴"],
    "杭州": ["阴", "小雨", "晴", "晴", "多云"],
}


class WeatherQuery(BaseModel):
    city: str = Field(description="中文城市名，例如上海")
    days: int = Field(ge=1, le=5, description="从明天起查询的天数，1 到 5")

    @field_validator("city")
    @classmethod
    def normalize_city(cls, value: str) -> str:
        city = value.strip().removesuffix("市").strip()
        if not city:
            raise ValueError("城市名不能为空")
        return city


def fetch_forecast(city: str) -> list[str] | None:
    if city == "模拟超时":
        raise TimeoutError
    return FORECASTS.get(city)


@tool(args_schema=WeatherQuery)
def get_weather(city: str, days: int) -> str:
    """查询单个城市从明天起的模拟预报。支持北京、上海、杭州。"""
    try:
        forecast = fetch_forecast(city)
    except TimeoutError as exc:
        raise ToolException("查询超时，请稍后重试。") from exc
    if forecast is None:
        return f"{city}暂无模拟预报。可查询：{'、'.join(FORECASTS)}。"
    return f"{city}从明天起 {days} 天（模拟）：{'、'.join(forecast[:days])}"


def validation_hint(error) -> str:
    fields = {item["loc"][0] for item in error.errors() if item["loc"]}
    if "city" in fields:
        return "请提供非空城市名，例如上海。"
    return "请将 days 改为 1 到 5 的整数。"


get_weather.handle_validation_error = validation_hint
get_weather.handle_tool_error = True


if __name__ == "__main__":
    for i, (city, days) in enumerate([(" 上海市 ", 2), ("上海", 7), ("成都", 2), ("模拟超时", 2)]):
        args = {"city": city, "days": days}
        msg = get_weather.invoke({"type": "tool_call", "name": get_weather.name,
                                  "id": f"demo-{i}", "args": args})
        print(f"{args} -> [{msg.status}] {msg.content}")
