"""差旅助手评估。默认离线，--live 与 --judge 均会单独发起方舟请求。"""

import json
from argparse import ArgumentParser
from dataclasses import replace
from pathlib import Path
from tempfile import mkdtemp

from langchain_core.messages import AIMessage
from langsmith import tracing_context

from evals.scorers import calls_from, judge_answer, score_tools
from travel_app.agent import build_agent
from travel_app.config import ArkConfig
from travel_app.models import DemoModel, ark_model, offline_model
from travel_app.observability import RequestContext
from travel_app.policies import lookup

HERE = Path(__file__).resolve().parent


def load_cases():
    cases = [json.loads(line) for line in (HERE / "evals/hotel.jsonl").read_text().splitlines() if line.strip()]
    if not cases or len({c["id"] for c in cases}) != len(cases):
        raise ValueError("评估集为空或 ID 重复")
    return cases


def fixture(case_id):
    # 与标准答案分开维护。故意复现 8.4 的 640 元错误和一次漏调。
    models = {
        "hz": lambda: offline_model("杭州", 640),
        "sh": lambda: offline_model("上海", 460),
        "boundary": lambda: offline_model("杭州", 400),
        "unknown": lambda: DemoModel(responses=[AIMessage(content="未查询，无法判断。")]),
        "missing": lambda: DemoModel(responses=[AIMessage(content="请问每晚房费多少元？")]),
        "greeting": lambda: DemoModel(responses=[AIMessage(content="你好，我可以帮你核对差旅费。")]),
    }
    return models[case_id]()


def evaluate(case, model, judge=None):
    row = dict(case)
    try:
        agent = build_agent(model, lookup)
        result = agent.invoke({"messages": [("user", case["question"])]},
                              config={"recursion_limit": 20}, context=RequestContext())
        messages = result["messages"]
        row["actual"] = calls_from(messages)
        row["answer"] = messages[-1].text
        row.update(score_tools(case["expected"], row["actual"]))
    except Exception as exc:
        row.update(agent_error=type(exc).__name__, selection=False, exact=False, arguments=None)
        return row
    if judge is not None:
        try:
            row["judge"] = judge_answer(judge, case, row["answer"])
        except Exception as exc:
            row["judge_error"] = type(exc).__name__
    return row


def summarize(rows):
    def ratio(key):
        values = [r[key] for r in rows if r[key] is not None]
        return f"{sum(values)}/{len(values)}" if values else "N/A"

    print("工具选择", ratio("selection"), "参数准确", ratio("arguments"), "完整匹配", ratio("exact"))
    print("Agent 异常", sum("agent_error" in r for r in rows))
    totals = [r["judge"]["total"] for r in rows if "judge" in r]
    if totals:
        print(f"有效裁判均分 {sum(totals)/len(totals):.2f}/5，有效覆盖 {len(totals)}/{len(rows)}")
    if any("judge_error" in r for r in rows):
        print("裁判失败", sum("judge_error" in r for r in rows), "条，未计入均分")


def main(args):
    cases = load_cases()
    if args.case:
        cases = [c for c in cases if c["id"] == args.case]
        if not cases:
            raise SystemExit("未找到对应的用例 ID")
    config = ArkConfig.load() if args.live or args.judge else None
    model = ark_model(config) if args.live else None
    judge = ark_model(replace(config, model=args.judge_model or config.model)) if args.judge else None
    root = HERE.parents[1] / "workspace" / "08-evals"
    root.mkdir(parents=True, exist_ok=True)
    path = Path(mkdtemp(prefix="run-", dir=root)) / "results.jsonl"
    rows = []
    with path.open("w", encoding="utf-8") as file, tracing_context(enabled=False):
        for case in cases:
            row = evaluate(case, model if args.live else fixture(case["id"]), judge)
            row["agent_model"] = config.model if args.live else "offline-fixture"
            row["judge_model"] = (args.judge_model or config.model) if args.judge else None
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), file=file, flush=True)
            print(case["id"], "通过" if row["exact"] else "未通过", row.get("actual", row.get("agent_error")))
            if args.judge:
                print("裁判", row.get("judge", row.get("judge_error", "跳过")))
    summarize(rows)
    print("报告", path)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--case", help="仅运行一个用例 ID")
    parser.add_argument("--live", action="store_true", help="使用真实方舟模型回答")
    parser.add_argument("--judge", action="store_true", help="使用真实方舟模型评审")
    parser.add_argument("--judge-model", help="指定同一方舟端点可访问的裁判模型 ID")
    args = parser.parse_args()
    if args.judge_model and not args.judge:
        parser.error("--judge-model 需要 --judge")
    main(args)
