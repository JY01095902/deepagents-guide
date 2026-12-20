from argparse import ArgumentParser

from travel_app.agent import build_agent
from travel_app.config import ArkConfig, SmithConfig
from travel_app.models import ark_model, offline_model
from travel_app.observability import configure_logging
from travel_app.policies import lookup
from travel_app.service import ask


def main():
    parser = ArgumentParser(description="核对单人单晚住宿费用")
    parser.add_argument("--city", default="杭州")
    parser.add_argument("--amount", type=int, default=460)
    parser.add_argument("--live", action="store_true", help="调用方舟，可能产生费用")
    parser.add_argument("--logs", action="store_true", help="向标准错误输出 JSON 日志")
    parser.add_argument("--trace", choices=["local", "smith"], help="本地运行树或上传 LangSmith")
    args = parser.parse_args()
    if args.logs:
        configure_logging()
    if args.amount < 0 or not args.city.strip():
        parser.error("请提供城市和非负整元房费")
    settings = SmithConfig.load() if args.trace == "smith" else None
    model = ark_model(ArkConfig.load()) if args.live else offline_model(args.city, args.amount)
    agent = build_agent(model, lookup)
    question = f"{args.city}出差一晚房费 {args.amount} 元，按公司制度超出多少？"
    print("[问题]", question)
    print("[回答]", ask(agent, question, trace=args.trace, settings=settings))


if __name__ == "__main__":
    main()
