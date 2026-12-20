"""用本地方舟配置生成行程。每次运行使用独立目录。"""

from argparse import ArgumentParser
from pathlib import Path
from tempfile import mkdtemp

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from langchain.agents.middleware import TodoListMiddleware
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool

from planning import live_model
from weather_tool import get_weather

ROOT = Path(__file__).resolve().parents[2] / "workspace" / "03-travel"
GOAL = "从明天起游览北京、上海、杭州，共五天。每天安排上午、下午活动，跨城时留出交通时间，雨天给室内备选。"


@tool
def get_attractions(city: str) -> str:
    """查询一个城市的示例景点，支持北京、上海、杭州。"""
    places = {
        "北京": "户外：天坛公园、颐和园；室内：首都博物馆、中国科技馆",
        "上海": "户外：外滩、滨江步道；室内：上海博物馆、上海自然博物馆",
        "杭州": "户外：西湖、太子湾公园；室内：杭州博物馆、中国丝绸博物馆",
    }
    return places.get(city.strip().removesuffix("市"), "暂无景点资料")


def run(model, goal, root):
    agent = create_deep_agent(
        model=model,
        tools=[get_weather, get_attractions],
        middleware=[TodoListMiddleware()],
        backend=FilesystemBackend(root_dir=root, virtual_mode=True),
        system_prompt=(
            "你是旅行助手。用工具查询所涉及城市的模拟天气和景点。"
            "将查询资料保存为 /research.md，将按天安排的中文行程保存为 /travel_plan.md。"
            "注明天气是模拟数据，未核实开放时间、预约和交通班次。"
            "只在当前文件空间工作，不要编造查询结果。"
        ),
    )
    last_plan = None
    seen = set()
    for state in agent.stream({"messages": [("user", goal)]}, stream_mode="values"):
        todos = state.get("todos")
        if todos and todos != last_plan:
            for item in todos:
                print("[计划]", item["status"], item["content"], flush=True)
            last_plan = todos
        for msg in state["messages"]:
            if isinstance(msg, ToolMessage) and msg.tool_call_id not in seen:
                seen.add(msg.tool_call_id)
                print(f"[{msg.name}] {msg.status} {msg.text[:120]}", flush=True)

    print("[回答]", state["messages"][-1].text)
    missing = []
    for name in ("research.md", "travel_plan.md"):
        path = root / name
        if path.is_file() and path.read_text(encoding="utf-8").strip():
            print("[已保存]", path)
        else:
            missing.append(name)
    if missing:
        raise SystemExit("未生成有效内容，请检查上方工具日志：" + ", ".join(missing))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("goal", nargs="?", default=GOAL)
    args = parser.parse_args()
    model = live_model()
    ROOT.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix="trip-", dir=ROOT))
    print("[输出目录]", folder, flush=True)
    run(model, args.goal, folder)
