"""对同一批问题分别测试基线、模型路由、路由加缓存。"""

from deepagents import create_deep_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langsmith import tracing_context

from travel_app.performance import FAQ, Meter, ModelPolicy, RateLimited
from travel_app.policies import lookup
from travel_app.tools import make_hotel_tool

COMPARE = "比较杭州和上海房费 460 元分别超出多少？"


class ExampleModel(BaseChatModel):
    tier: str

    @property
    def _llm_type(self):
        return self.tier

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *args, **kwargs):
        if messages[-1].text == FAQ:
            answer = AIMessage(content="住宿费是出差期间入住酒店等住宿场所产生的费用。")
            counts = (100, 20)
        elif isinstance(messages[-1], ToolMessage):
            answer = AIMessage(content=" ".join(m.text for m in messages if isinstance(m, ToolMessage)))
            counts = (300, 60)
        else:
            calls = [dict(name="check_hotel", args={"city": city, "amount": 460}, id=f"hotel-{i}")
                     for i, city in enumerate(["杭州", "上海"])]
            answer = AIMessage(content="", tool_calls=calls)
            counts = (200, 40)
        answer.usage_metadata = dict(input_tokens=counts[0], output_tokens=counts[1],
                                     total_tokens=sum(counts))
        return ChatResult(generations=[ChatGeneration(message=answer)])


def build(**options):
    policy = ModelPolicy(ExampleModel(tier="fast"), ExampleModel(tier="pro"), **options)
    return create_deep_agent(model=policy.models["pro"], tools=[make_hotel_tool(lookup)],
                             context_schema=Meter, middleware=[policy])


def ask(agent, question, user="alice"):
    meter = Meter(user)
    result = agent.invoke({"messages": [("user", question)]}, context=meter)
    return result["messages"][-1].text, meter


def run(label, **options):
    agent = build(**options)
    meters = []
    for question in (FAQ, FAQ, COMPARE):
        answer, m = ask(agent, question)
        print(label, m.routes, "缓存命中" if m.hits else "模型执行", answer)
        meters.append(m)
    if any(m.unknown for m in meters):
        raise ValueError("存在未返回用量的调用，无法比较完整成本")
    total = sum(m.cost for m in meters)
    print(f"[{label}] 调用 {sum(m.calls for m in meters)} 次，输入 {sum(m.inputs for m in meters)}，"
          f"输出 {sum(m.outputs for m in meters)}，模拟成本 {total:.6f} 元")
    return total


def main():
    baseline = run("基线", route=False, cache=False)
    run("仅路由", cache=False)
    optimized = run("路由和缓存")
    print(f"[模拟节省] {(baseline - optimized) / baseline:.1%}")
    agent = build(cache=False, rpm=2)
    for i in range(3):
        try:
            ask(agent, FAQ)
            print(f"[限流] 第 {i+1} 次放行")
        except RateLimited as exc:
            print(f"[限流] 第 {i+1} 次拒绝，{exc}")


if __name__ == "__main__":
    with tracing_context(enabled=False):
        main()
