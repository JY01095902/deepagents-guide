"""8.11 每个 API 进程独立创建图，使用同一个 MongoDB 和 Redis。"""
import asyncio
import logging
import os
from contextlib import asynccontextmanager
from secrets import token_hex

from fastapi import HTTPException

from .api import build_app
from .api_agent import build_api_agent
from .sessions import Sessions, demo_auth

RELEASE = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
end
return 0
"""


class ClusterSessions:
    config = staticmethod(Sessions.config)

    def __init__(self, collection, redis):
        self.collection = collection
        self.redis = redis
        self.slots = asyncio.Semaphore(2)

    async def list_threads(self, user):
        def read():
            return sorted(row["tid"] for row in self.collection.find({"user": user}, {"tid": 1}))
        return await asyncio.to_thread(read)

    async def exists(self, user, thread_id):
        row = await asyncio.to_thread(self.collection.find_one, {"_id": f"{user}:{thread_id}"})
        return row is not None

    async def register(self, user, thread_id):
        await asyncio.to_thread(
            self.collection.update_one, {"_id": f"{user}:{thread_id}"},
            {"$setOnInsert": {"user": user, "tid": thread_id}}, upsert=True,
        )

    @asynccontextmanager
    async def claim(self, user, thread_id):
        key, owner = f"trip:lock:{user}:{thread_id}", token_hex(24)
        try:
            await asyncio.wait_for(self.slots.acquire(), timeout=5)
        except TimeoutError:
            raise HTTPException(503, "服务繁忙") from None
        try:
            try:
                async with asyncio.timeout(20):
                    if not await self.redis.set(key, owner, nx=True, ex=60):
                        raise HTTPException(409, "会话正在运行")
                    yield self.config(user, thread_id)
            except TimeoutError:
                raise HTTPException(503, "执行超时，请先查询会话状态") from None
            finally:
                # SET 响应可能丢失。即使获取结果未知也只能删除自己的锁。
                try:
                    await self.redis.eval(RELEASE, 1, key, owner)
                except Exception:
                    logging.exception("释放会话锁失败，等待租约到期")
        finally:
            self.slots.release()


def create_cluster_app():
    from langgraph.checkpoint.mongodb import MongoDBSaver
    from pymongo import MongoClient
    from pymongo.errors import PyMongoError
    from redis.asyncio import Redis
    from redis.exceptions import RedisError
    from fastapi.responses import JSONResponse

    identify = demo_auth(os.environ["TRIP_ALICE_TOKEN"], os.environ["TRIP_BOB_TOKEN"])
    mongo = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=3000, timeoutMS=5000)
    redis = Redis.from_url(os.environ["REDIS_URL"], socket_timeout=2, socket_connect_timeout=2)
    saver = MongoDBSaver(mongo, db_name="trip")
    sessions = ClusterSessions(mongo.trip.threads, redis)

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            await redis.aclose()
            mongo.close()

    app = build_app(identify, agent=build_api_agent(checkpointer=saver),
                    sessions=sessions, lifespan=lifespan)

    @app.exception_handler(PyMongoError)
    @app.exception_handler(RedisError)
    async def unavailable(request, exc):
        return JSONResponse({"detail": "共享服务不可用"}, status_code=503)

    @app.middleware("http")
    async def instance_header(request, call_next):
        response = await call_next(request)
        response.headers["X-Trip-Instance"] = os.environ["INSTANCE"]
        return response

    @app.get("/readyz")
    async def ready():
        await asyncio.gather(asyncio.to_thread(mongo.admin.command, "ping"), redis.ping())
        return {"instance": os.environ["INSTANCE"]}

    return app
