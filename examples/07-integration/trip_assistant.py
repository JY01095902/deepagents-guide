"""7.8 先收集证据，核验通过后按需生成 Excel。"""

import asyncio
import json
import os
import re
from argparse import ArgumentParser
from pathlib import Path
from tempfile import mkdtemp

from deepagents import create_deep_agent
from langchain_core.messages import AIMessage, ToolMessage

from agentic_rag import make_tool
from docker_backend import sandbox
from mcp_client import OfflineModel, local_tools
from trip_report import generate

HERE = Path(__file__).resolve().parent
QUESTION = ("一人从上海到杭州出差两天一晚，预算1000元，没有统一供餐。查询杭州天气、"
            "往返车次及单程票价，核实杭州住宿、市内交通、伙食补助和城际交通制度，规划行程。")


def model(live):
    if live:
        from dotenv import load_dotenv
        from langchain_openai import ChatOpenAI
        load_dotenv(".env", override=True)
        return ChatOpenAI(model=os.environ["ARK_MODEL"], api_key=os.environ["ARK_API_KEY"],
                          base_url=os.environ["ARK_BASE_URL"], use_responses_api=True, max_retries=0)
    requests = [("get_weather", {"city": "杭州"}), ("get_train", {})]
    requests += [("search_policy", {"query": q}) for q in
                 ("杭州住宿", "杭州市内交通", "杭州伙食补助", "城际交通")]
    calls = [dict(name=name, args=args, id=f"trip-{i}") for i, (name, args) in enumerate(requests)]
    return OfflineModel(responses=[AIMessage(content="", tool_calls=calls),
                                   AIMessage(content="资料收集结束。")])


async def collect(live, backend):
    async with local_tools(HERE / "travel_server.py") as tools:
        agent = create_deep_agent(model=model(live), tools=[*tools, make_tool(backend)],
                                  system_prompt="仅依据工具回执规划，缺少信息时明确说明。")
        result = await agent.ainvoke({"messages": [("user", QUESTION)]})
    if live:
        print("[模型建议]", result["messages"][-1].text)
    return [m for m in result["messages"] if isinstance(m, ToolMessage) and m.status == "success"]


def assemble(messages):
    rules = {}
    weather = train = ""
    for msg in messages:
        if msg.name == "get_weather" and msg.text.startswith("杭州"):
            weather = msg.text
        elif msg.name == "get_train":
            train = msg.text
        elif msg.name == "search_policy":
            for line in msg.text.splitlines():
                if match := re.fullmatch(r"\[(.+?) / (.+?)\] (.+)", line):
                    source, title, text = match.groups()
                    rules[title] = (source, text)
    if not weather or "二等座" not in rules.get("城际交通", ("", ""))[1]:
        raise ValueError("缺少杭州天气或二等座制度依据，停止出表")

    def amount(text, pattern):
        match = re.search(pattern + r"\s*(\d+)\s*元", text)
        if not match:
            raise ValueError(f"未核实金额：{pattern}")
        return int(match[1])

    items = [["往返高铁", amount(train, "二等座单程"), 2, f"MCP 班次 + {rules['城际交通'][0]} / 城际交通"]]
    for title, pattern, qty in [("杭州住宿", "每人每晚最高", 1),
                                ("杭州市内交通", "每人每天合计不超过", 2),
                                ("杭州伙食补助", "每人每天", 2)]:
        if title not in rules:
            raise ValueError(f"缺少条款：{title}")
        source, text = rules[title]
        items.append([title, amount(text, pattern), qty, f"{source} / {title}"])
    return dict(items=items, weather=weather, train=train, budget=1000)


def export(data, local):
    if local:
        print("[本地演示] 仅调用项目自带的固定报表函数，不启动沙箱")
        content, total = generate(data)
        print("预计合计", total, "元")
    else:
        with sandbox() as box:
            uploads = box.upload_files([("/work/input.json", json.dumps(data).encode()),
                                        ("/work/report.py", (HERE / "trip_report.py").read_bytes())])
            if any(item.error for item in uploads):
                raise RuntimeError("上传失败")
            result = box.execute("python3 /work/report.py")
            if result.exit_code != 0:
                raise RuntimeError(result.output)
            print(result.output.strip())
            report = box.download_files(["/work/trip.xlsx"])[0]
            if report.error or not report.content:
                raise RuntimeError("下载失败")
            content = report.content
    root = HERE.parents[1] / "workspace" / "07-sandbox"
    root.mkdir(parents=True, exist_ok=True)
    target = Path(mkdtemp(prefix="trip-", dir=root)) / "trip.xlsx"
    target.write_bytes(content)
    print("[Excel]", target)
    return target


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--local-report", action="store_true", help="使用本地固定报表函数")
    parser.add_argument("--live", action="store_true", help="方舟自主调用工具，可能产生费用")
    parser.add_argument("--backend", choices=["text", "vector"], default="text")
    args = parser.parse_args()
    if args.backend == "vector":
        from importlib.util import find_spec
        if not all(find_spec(name) for name in ("qdrant_client", "fastembed")):
            raise SystemExit("请先按 7.5 安装向量检索依赖并执行 build。")
        from contextlib import closing
        from rag_store import collection_name, connect, load_chunks
        with closing(connect()) as db:
            if not db.collection_exists(collection_name(load_chunks())):
                raise SystemExit("请先按 7.5 执行 build。")
    try:
        data = assemble(asyncio.run(collect(args.live, args.backend)))
    except ValueError as exc:
        raise SystemExit(f"未生成报表：{exc}") from exc
    print(data["weather"], data["train"])
    for name, price, qty, source in data["items"]:
        print(name, price, "×", qty, source)
    export(data, args.local_report)
