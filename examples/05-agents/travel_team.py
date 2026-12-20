"""上海到杭州的旅行团队。默认离线，--live 使用方舟自主委派。"""

import os
from argparse import ArgumentParser
from pathlib import Path
from shutil import copytree
from tempfile import mkdtemp

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from dotenv import load_dotenv
from langchain.agents.middleware import TodoListMiddleware, wrap_model_call
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from architecture import get_weather
from budget_team import calculate

HERE = Path(__file__).resolve().parent
QUESTION = "一人明天从上海出发，后天在杭州。预算 1000 元。综合天气、景点、交通和费用，提交两天行程。"
PREFERENCE = "喜欢博物馆，每天最多一个主要景点。"


@tool
def places() -> str:
    """查询上海和杭州的模拟景点及门票。"""
    return "上海博物馆、杭州博物馆均为室内，示例门票均为 0 元。"


@tool
def train() -> str:
    """查询上海到杭州的模拟单程班次及车费。"""
    return "第一天 16:00 上海出发，17:00 抵达杭州，车费 100 元。"


@tool
def forecast() -> str:
    """查询行程两天的模拟天气。"""
    return get_weather.invoke({"city": "上海"}) + "；杭州后天晴。"


ROLES = {
    "weather": ("查询两天天气并评估户外风险", forecast),
    "attractions": ("筛选上海和杭州的景点并核实示例票价", places),
    "transport": ("查询上海至杭州的班次、时间和票价", train),
    "budget": ("按预算技能核算费用和机动金", calculate),
}


@wrap_model_call
def preferences(request, handler):
    item = request.runtime.store.get(("users", request.runtime.context["user_id"]), "travel")
    if not item:
        return handler(request)
    note = HumanMessage(content="旅行偏好：" + item.value["text"])
    return handler(request.override(messages=[note, *request.messages]))


def build_team(root, models):
    store = InMemoryStore()
    store.put(("users", "1001"), "travel", {"text": PREFERENCE})
    children = []
    for role, (description, operation) in ROLES.items():
        child = dict(name=role, description=description, model=models[role],
                     system_prompt="使用所配业务工具，简短返回数据和限制，不编造。",
                     tools=[operation])
        if role == "budget":
            child["skills"] = ["/finance/"]
        children.append(child)
    return create_deep_agent(
        model=models["main"], subagents=children, skills=["/guides/"],
        backend=FilesystemBackend(root_dir=root, virtual_mode=True),
        middleware=[TodoListMiddleware(), preferences], context_schema=dict,
        checkpointer=InMemorySaver(), store=store,
        system_prompt="你是旅行协调员。按需委派，给相关助手传递偏好。住宿按一晚400元、"
        "餐饮两天共200元、市内交通共100元估算。核对时间和预算，用模拟数据，"
        "将报告写到 /travel_plan.md。只操作本次工作目录。",
    )


def main(live):
    if live:
        load_dotenv(HERE.parents[1] / ".env")
        model = ChatOpenAI(model=os.environ["ARK_MODEL"], api_key=os.environ["ARK_API_KEY"],
                           base_url=os.environ["ARK_BASE_URL"], use_responses_api=True)
        models = dict.fromkeys(["main", *ROLES], model)
    else:
        from team_fixture import offline_models
        models = offline_models(PREFERENCE)

    base = HERE.parents[1] / "workspace" / "05-team"
    base.mkdir(parents=True, exist_ok=True)
    root = Path(mkdtemp(prefix="trip-", dir=base))
    print("[目录]", root)
    for skill in ("day-plan", "trip-report", "trip-budget"):
        folder = "finance" if skill == "trip-budget" else "guides"
        copytree(HERE / "skills" / skill, root / folder / skill)
    agent = build_team(root, models)
    config = {"configurable": {"thread_id": "1001:trip"}, "max_concurrency": 3}
    result = agent.invoke({"messages": [("user", QUESTION)]}, config=config,
                          context={"user_id": "1001"})
    for msg in result["messages"]:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            print("[同轮请求]", [c["args"].get("subagent_type", c["name"]) for c in msg.tool_calls])
        if isinstance(msg, ToolMessage) and (msg.name == "task" or msg.status == "error"):
            print("[回执]", msg.text)
    print("[清单]", result.get("todos") or "未使用")
    report = root / "travel_plan.md"
    if not report.is_file() or not report.read_text(encoding="utf-8").strip():
        raise SystemExit("未检测到非空报告，请检查上方回执和输出目录。")
    print("[报告]", report)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="可能产生多次模型费用")
    main(parser.parse_args().live)
