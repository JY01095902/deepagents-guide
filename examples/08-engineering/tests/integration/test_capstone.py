"""离线合约测试。真实容器验收使用 capstone.py。"""
import unittest
from importlib.util import find_spec
from unittest.mock import AsyncMock, MagicMock

if not find_spec("fastapi") or not find_spec("httpx"):
    raise unittest.SkipTest("需要 FastAPI 和 httpx")

import httpx
from fastapi import HTTPException
from langgraph.checkpoint.memory import InMemorySaver

from capstone import run, source
from travel_app.api import build_app
from travel_app.api_agent import build_api_agent
from travel_app.cluster import ClusterSessions, RELEASE
from travel_app.sessions import demo_auth


class CapstoneTest(unittest.IsolatedAsyncioTestCase):
    async def scenario(self, decision, race=False, gateway=False):
        saver, rows, redis = InMemorySaver(), {}, AsyncMock()
        locks = {}

        async def acquire(key, owner, **kwargs):
            return locks.setdefault(key, owner) == owner

        async def release(script, count, key, owner):
            if locks.get(key) == owner:
                del locks[key]

        redis.set.side_effect = acquire
        redis.eval.side_effect = release
        collection = MagicMock()
        collection.find.side_effect = lambda q, fields: [r for r in rows.values() if r["user"] == q["user"]]
        collection.find_one.side_effect = lambda q: rows.get(q["_id"])
        collection.update_one.side_effect = lambda q, v, **kw: rows.setdefault(q["_id"], v["$setOnInsert"])

        def client(name):
            app = build_app(demo_auth("alice", "bob"), agent=build_api_agent(checkpointer=saver),
                            sessions=ClusterSessions(collection, redis))
            @app.middleware("http")
            async def label(request, call_next):
                response = await call_next(request)
                response.headers["X-Trip-Instance"] = name
                return response

            return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

        async with client("a") as a, client("b") as b:
            if gateway:
                seen = []

                async def forward(request):
                    target = (b, a)[len(seen) % 2]
                    response = await target.send(request)
                    seen.append(source(response))
                    return response

                async with httpx.AsyncClient(transport=httpx.MockTransport(forward),
                                             base_url="http://gateway") as proxy:
                    result = await run(proxy, proxy, "alice", "bob", decision)
                self.assertEqual(set(seen), {"A", "B"})
            else:
                result = await run(a, b, "alice", "bob", decision, race=race)
            self.assertFalse(locks)
            return result

    async def test_single_gateway(self):
        self.assertIn("模拟预订成功", await self.scenario("approve", gateway=True))

    async def test_approve(self):
        self.assertIn("模拟预订成功", await self.scenario("approve"))

    async def test_reject(self):
        self.assertIn("未提交订单", await self.scenario("reject"))

    async def test_race(self):
        self.assertIn("模拟预订成功", await self.scenario("approve", race=True))

    async def test_lock(self):
        redis = AsyncMock()
        redis.set.side_effect = [True, None]
        a, b = ClusterSessions(None, redis), ClusterSessions(None, redis)
        async with a.claim("alice", "trip"):
            with self.assertRaises(HTTPException) as exc:
                async with b.claim("alice", "trip"):
                    self.fail("重复获取同一会话锁")
            self.assertEqual(exc.exception.status_code, 409)
        key, owner = redis.set.await_args_list[0].args
        self.assertEqual(key, "trip:lock:alice:trip")
        self.assertEqual(redis.set.await_args_list[0].kwargs, {"nx": True, "ex": 60})
        self.assertNotEqual(owner, redis.set.await_args.args[1])
        redis.eval.assert_awaited_with(RELEASE, 1, key, owner)
