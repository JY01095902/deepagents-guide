"""本地教学用身份映射与单进程会话调度。"""

import asyncio
from contextlib import asynccontextmanager
from secrets import compare_digest

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


def demo_auth(alice_token, bob_token):
    tokens = {"alice": alice_token, "bob": bob_token}
    if any(not t or not t.isascii() or any(c.isspace() for c in t) for t in tokens.values()) or alice_token == bob_token:
        raise ValueError("请设置两个不同且非空的演示令牌 TRIP_ALICE_TOKEN 和 TRIP_BOB_TOKEN")

    async def identify(auth: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False))):
        if auth and auth.credentials.isascii():
            for user, token in tokens.items():
                if compare_digest(auth.credentials, token):
                    return user
        raise HTTPException(401, "缺少或无效的访问令牌", headers={"WWW-Authenticate": "Bearer"})

    return identify


class Sessions:
    def __init__(self, limit=2):
        self.slots = asyncio.Semaphore(limit)
        self.busy = set()
        self.threads = set()

    async def list_threads(self, user):
        return sorted(tid for owner, tid in self.threads if owner == user)

    async def exists(self, user, thread_id):
        return (user, thread_id) in self.threads

    async def register(self, user, thread_id):
        self.threads.add((user, thread_id))

    @staticmethod
    def config(user, thread_id):
        return {"configurable": {"thread_id": f"{user}:{thread_id}"}}

    @asynccontextmanager
    async def claim(self, user, thread_id):
        key = (user, thread_id)
        # 单事件循环中，检查和占用之间没有 await。
        if key in self.busy:
            raise HTTPException(409, "会话正在运行")
        self.busy.add(key)
        try:
            try:
                await asyncio.wait_for(self.slots.acquire(), timeout=5)
            except TimeoutError:
                raise HTTPException(503, "服务繁忙，请稍后重试") from None
            try:
                yield self.config(*key)
            finally:
                self.slots.release()
        finally:
            self.busy.discard(key)
