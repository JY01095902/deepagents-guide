"""5.8 离线模型脚本。只预设演示路径，不参与 --live。"""

from itertools import count

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage


class Fixture(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, **kwargs):
        if self.i == 0:
            print(f"[{self.name} 输入]", [m.text for m in messages if m.type == "human"])
        if messages[-1].type == "tool":
            print(f"[{self.name} 工具]", messages[-1].name, messages[-1].status)
        return super()._generate(messages, **kwargs)


def offline_models(preference):
    ids = count()

    def call(name, **args):
        return dict(name=name, args=args, id=f"demo-{next(ids)}")

    def batch(*calls):
        return AIMessage(content="", tool_calls=list(calls))

    def delegate(role, goal):
        return call("task", subagent_type=role, description=goal)

    def read(path):
        return batch(call("read_file", file_path=f"/{path}/SKILL.md"))

    def plan(status):
        return batch(call("write_todos", todos=[dict(content="核对两日交通、活动及预算并交付报告", status=status)]))

    def worker(name, answer, *requests):
        return Fixture(name=name, responses=[*requests, AIMessage(content=answer)])

    report = f"""# 上海 → 杭州两日游（离线模拟）
偏好：{preference}

## 第一天 · 上海到杭州
上海大雨，上午参观上海博物馆。午餐后 14:00 前往车站，预留转场时间。
16:00 出发，17:00 抵达杭州，晚间入住休息。

## 第二天 · 杭州
晴。上午参观杭州博物馆，下午自由休息，晚上自行安排。
两天均选室内景点。请提前核实开放时间、预约和班次。

## 单人预算
单程车票 100 元，住宿 400 元，餐饮 200 元，市内交通 100 元，模拟门票 0 元。
小计 800 元，10% 机动金 80 元，合计 880 元。预算 1000 元，余额 120 元。未含返程。
"""
    return {
        "weather": worker("天气", "上海大雨，杭州晴。", batch(call("forecast"))),
        "attractions": worker("景点", "上海博物馆、杭州博物馆，模拟门票 0 元。", batch(call("places"))),
        "transport": worker("交通", "首日 16:00 至 17:00，上海至杭州 100 元。", batch(call("train"))),
        "budget": worker("预算", "合计 880 元，余 120 元。", read("finance/trip-budget"),
                         batch(call("calculate", costs=[100, 400, 200, 100, 0], reserve_percent=10))),
        "main": worker("主助手", "已交付报告。",
                       plan("in_progress"),
                       batch(delegate("weather", "查询上海明天和杭州后天天气。"),
                             delegate("attractions", "推荐上海和杭州景点，附票价。" + preference),
                             delegate("transport", "查询首日上海至杭州单程交通。")),
                       batch(delegate("budget", "车票100、住宿400、餐饮200、市内交通100、门票0，预算1000元。")),
                       read("guides/day-plan"), read("guides/trip-report"),
                       batch(call("write_file", file_path="/travel_plan.md", content=report)),
                       plan("completed")),
    }
