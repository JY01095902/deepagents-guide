import asyncio
import unittest
from importlib.util import find_spec
from unittest.mock import patch

if find_spec("fastapi"):
    import httpx
    from travel_app.api import build_app
    from travel_app.api_agent import build_api_agent
    from travel_app.sessions import demo_auth, Sessions


@unittest.skipUnless(find_spec("fastapi"), "8.8 需要 FastAPI")
class MultiUserTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.agent = build_api_agent()
        app = build_app(demo_auth("token-a", "token-b"), agent=self.agent)
        self.client = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"))
        self.a = {"Authorization": "Bearer token-a"}
        self.b = {"Authorization": "Bearer token-b"}

    async def chat(self, auth, tid, msg):
        return await self.client.post("/chat", headers=auth, json={"thread_id": tid, "message": msg})

    async def test_private_history(self):
        self.assertEqual((await self.client.get("/threads")).status_code, 401)
        await self.chat(self.a, "trip", "杭州房费460元")
        await self.chat(self.a, "trip", "杭州房费500元")
        await self.chat(self.b, "trip", "上海房费300元")
        await self.chat(self.a, "private", "你好")
        a = await self.client.get("/threads/trip", headers=self.a)
        b = await self.client.get("/threads/trip", headers=self.b)
        self.assertEqual(len(a.json()["messages"]), 4)
        self.assertNotIn("上海", a.text)
        self.assertNotIn("杭州", b.text)
        self.assertEqual((await self.client.get("/threads", headers=self.b)).json(), ["trip"])
        self.assertEqual((await self.client.get("/threads/private", headers=self.b)).status_code, 404)

    async def test_private_resume(self):
        pending = (await self.chat(self.a, "trip", "预订杭州酒店一晚")).json()
        body = dict(thread_id="trip", interrupt_id=pending["interrupt_id"], decision="approve")
        self.assertEqual((await self.client.post("/resume", headers=self.b, json=body)).status_code, 409)
        stream = await self.client.post("/chat/stream", headers=self.b,
                                        json=dict(thread_id="trip", message="上海房费400元"))
        self.assertIn("event: done", stream.text)
        self.assertIsNone((await self.client.get("/threads/trip", headers=self.b)).json()["pending"])
        self.assertEqual((await self.client.post("/resume", headers=self.a, json=body)).status_code, 200)

    async def test_two_active_one_waiting_same_thread_rejected(self):
        entered = asyncio.Queue()
        release = asyncio.Event()
        original = self.agent.ainvoke

        async def hold(payload, config):
            await entered.put(config["configurable"]["thread_id"])
            await release.wait()
            return await original(payload, config)

        with patch.object(self.agent, "ainvoke", side_effect=hold):
            tasks = [asyncio.create_task(self.chat(auth, "trip", "你好")) for auth in (self.a, self.b)]
            try:
                async with asyncio.timeout(3):
                    self.assertEqual({await entered.get(), await entered.get()}, {"alice:trip", "bob:trip"})
                    self.assertEqual((await self.chat(self.a, "trip", "你好")).status_code, 409)
                    tasks.append(asyncio.create_task(self.chat(self.a, "other", "你好")))
                    await asyncio.sleep(0)
                    self.assertTrue(entered.empty())
                    release.set()
                    self.assertEqual(await entered.get(), "alice:other")
            finally:
                release.set()
                results = await asyncio.gather(*tasks)
            self.assertTrue(all(r.status_code == 200 for r in results))

    async def test_cancel_releases_thread(self):
        sessions = Sessions(limit=1)
        entered = asyncio.Event()

        async def wait():
            async with sessions.claim("alice", "trip"):
                entered.set()
                await asyncio.Event().wait()

        task = asyncio.create_task(wait())
        await entered.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        async with sessions.claim("alice", "trip"):
            pass
