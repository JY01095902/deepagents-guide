"""通过进程内 ASGI 请求体验两个用户共享一个应用，无需启动端口。"""

import asyncio
from secrets import token_hex

import httpx

from travel_app.api import build_app
from travel_app.sessions import demo_auth


async def main():
    alice, bob = token_hex(24), token_hex(24)
    app = build_app(demo_auth(alice, bob))

    def auth(token):
        return {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        async def chat(token, tid, message):
            r = await client.post("/chat", headers=auth(token), json={"thread_id": tid, "message": message})
            return r.raise_for_status().json()

        replies = await asyncio.gather(
            chat(alice, "trip", "杭州房费460元"),
            chat(bob, "trip", "上海房费460元"),
            chat(alice, "other", "北京房费460元"),
        )
        for key, reply in zip(["Alice/trip", "Bob/trip", "Alice/other"], replies):
            print(key, reply["answer"])
        for name, token in [("Alice", alice), ("Bob", bob)]:
            threads = await client.get("/threads", headers=auth(token))
            print(name, "的会话", threads.json())

        pending = await chat(alice, "trip", "预订杭州酒店一晚")
        body = dict(thread_id="trip", interrupt_id=pending["interrupt_id"], decision="approve")
        for name, token in [("Bob", bob), ("Alice", alice)]:
            r = await client.post("/resume", headers=auth(token), json=body)
            print(name, "审批", r.status_code, r.json())


if __name__ == "__main__":
    asyncio.run(main())
