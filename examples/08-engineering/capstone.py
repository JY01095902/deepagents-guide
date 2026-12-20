"""8.11 通过真实 HTTP 验证两个容器的共享状态。"""
import asyncio
import json
import os
from uuid import uuid4

import httpx


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def source(response):
    return response.headers.get("X-Trip-Instance", "?").upper()


async def run(a, b, alice, bob, decision="approve", *, pause=False, race=False):
    tid = uuid4().hex
    print("thread_id", tid)

    def auth(token):
        return {"Authorization": f"Bearer {token}"}

    query = {"thread_id": tid, "message": "杭州房费460元"}
    result = await a.post("/chat/stream", headers=auth(alice), json=query)
    events = {}
    for block in result.raise_for_status().text.strip().split("\n\n"):
        event, data = block.splitlines()
        events.setdefault(event.removeprefix("event: "), []).append(json.loads(data.removeprefix("data: ")))
    answer = "".join(chunk["text"] for chunk in events["delta"])
    require(answer == events["done"][0]["answer"] and "超出 60 元" in answer, "核算结果异常")
    print(f"[{source(result)}] 流式核算", answer)

    booking = dict(query, message="预订杭州酒店一晚")
    submitted = await a.post("/chat", headers=auth(alice), json=booking)
    pending = submitted.raise_for_status().json()
    require(pending["status"] == "approval_required", "预订未暂停")
    print(f"[{source(submitted)}] 等待审批", pending["actions"][0]["name"])

    if pause:
        await asyncio.to_thread(input, "可在另一终端重启 API，待就绪后按回车继续 ")
    history = f"/threads/{tid}"
    directory = (await b.get("/threads", headers=auth(alice))).raise_for_status().json()
    require(tid in directory, "会话目录缺少刚发起的请求")
    state = (await b.get(history, headers=auth(alice))).raise_for_status().json()
    require(state["pending"] == pending, "未读到相同的待审批操作")
    body = dict(thread_id=tid, interrupt_id=state["pending"]["interrupt_id"], decision=decision)
    other = await b.post("/resume", headers=auth(bob), json=body)
    require(other.status_code == 409, "跨用户隔离失败")
    print(f"[{source(other)}] Bob 尝试处理 Alice 的审批", other.status_code)

    if race:
        responses = await asyncio.gather(*(
            client.post("/resume", headers=auth(alice), json=body) for client in (a, b)
        ))
        codes = [r.status_code for r in responses]
        print("并发审批", [(source(r), r.status_code) for r in responses])
        require(sorted(codes) == [200, 409], "两次审批必须恰好一次成功")
        winner = codes.index(200)
        accepted = responses[winner]
    else:
        accepted = await b.post("/resume", headers=auth(alice), json=body)
    reply = accepted.raise_for_status().json()
    expected = "模拟预订成功" if decision == "approve" else "未提交订单"
    require(reply["status"] == "completed" and expected in reply["answer"], "审批结果异常")
    print(f"[{source(accepted)}] Alice", reply["answer"])

    repeat = await a.post("/resume", headers=auth(alice), json=body)
    require(repeat.status_code == 409, "重复审批未被拦截")
    final = (await a.get(history, headers=auth(alice))).raise_for_status().json()
    require(final["pending"] is None and final["messages"][-1]["text"] == reply["answer"],
            "未读到处理结果")
    print(f"[{source(repeat)}] 重复审批 409，历史已更新")
    return reply["answer"]


async def main(args):
    alice, bob = os.environ["TRIP_ALICE_TOKEN"], os.environ["TRIP_BOB_TOKEN"]
    if not args.direct:
        async with httpx.AsyncClient(base_url=args.gateway, timeout=30, trust_env=False) as client:
            info = (await client.get("/readyz")).raise_for_status().json()
            require(info["instance"] in ("a", "b"), "网关未连接到差旅服务")
            return await run(client, client, alice, bob, args.decision, pause=args.pause, race=args.race)
    async with (httpx.AsyncClient(base_url=args.a, timeout=30, trust_env=False) as a,
                httpx.AsyncClient(base_url=args.b, timeout=30, trust_env=False) as b):
        for client, name in ((a, "a"), (b, "b")):
            info = (await client.get("/readyz")).raise_for_status().json()
            require(info["instance"] == name, "实例地址不匹配")
        await run(a, b, alice, bob, args.decision, pause=args.pause, race=args.race)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--decision", choices=["approve", "reject"], default="approve")
    parser.add_argument("--gateway", default="http://127.0.0.1:8080")
    parser.add_argument("--direct", action="store_true", help="配合 direct.yaml 指定 A 和 B")
    parser.add_argument("--a", default="http://127.0.0.1:8011")
    parser.add_argument("--b", default="http://127.0.0.1:8012")
    parser.add_argument("--race", action="store_true")
    parser.add_argument("--pause", action="store_true")
    asyncio.run(main(parser.parse_args()))
