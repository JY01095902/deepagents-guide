"""8.7 单用户入口和 8.8 多用户入口，共用一套异步路由。"""

import json
import os
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessageChunk
from langgraph.types import Command
from langsmith import tracing_context
from pydantic import BaseModel, Field

from .api_agent import build_api_agent
from .sessions import Sessions, demo_auth


class Thread(BaseModel):
    thread_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")


class Chat(Thread):
    message: str = Field(min_length=1, max_length=500)


class Resume(Thread):
    interrupt_id: str = Field(min_length=1, max_length=128)
    decision: Literal["approve", "reject"]


def sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def response(thread_id, messages, interrupts):
    if interrupts:
        pending = interrupts[0]
        return {"status": "approval_required", "thread_id": thread_id,
                "interrupt_id": pending.id, "actions": pending.value["action_requests"]}
    return {"status": "completed", "thread_id": thread_id, "answer": messages[-1].text}


def create_app():
    """保留 8.7 本地单用户入口。"""
    return build_app(lambda: "local")


def create_multi_app():
    return build_app(demo_auth(os.getenv("TRIP_ALICE_TOKEN"), os.getenv("TRIP_BOB_TOKEN")))


def build_app(identify, *, agent=None, limit=2, sessions=None, lifespan=None):
    app = FastAPI(title="差旅助手", lifespan=lifespan)
    if agent is None:
        agent = build_api_agent()
    if sessions is None:
        sessions = Sessions(limit)

    @app.get("/threads")
    async def threads(user: str = Depends(identify)):
        return await sessions.list_threads(user)

    @app.get("/threads/{thread_id}")
    async def history(thread_id: str, user: str = Depends(identify)):
        if not await sessions.exists(user, thread_id):
            raise HTTPException(404, "会话不存在")
        state = await agent.aget_state(sessions.config(user, thread_id))
        items = [{"role": m.type, "text": m.text} for m in state.values.get("messages", [])
                 if m.type in ("human", "ai") and m.text]
        return {"thread_id": thread_id, "messages": items,
                "pending": response(thread_id, [], state.interrupts) if state.interrupts else None}

    @asynccontextmanager
    async def session(body, user):
        async with sessions.claim(user, body.thread_id) as config:
            pending = (await agent.aget_state(config)).interrupts
            if isinstance(body, Resume):
                if not pending or pending[0].id != body.interrupt_id:
                    raise HTTPException(409, "审批不存在、已处理或不属于当前会话")
            elif pending:
                raise HTTPException(409, "请先处理当前会话的审批")
            await sessions.register(user, body.thread_id)
            yield config

    async def invoke(body, payload, user):
        async with session(body, user) as config:
            with tracing_context(enabled=False):
                result = await agent.ainvoke(payload, config)
            return response(body.thread_id, result["messages"], result.get("__interrupt__"))

    @app.post("/chat")
    async def chat(body: Chat, user: str = Depends(identify)):
        return await invoke(body, {"messages": [("user", body.message)]}, user)

    @app.post("/resume")
    async def resume(body: Resume, user: str = Depends(identify)):
        decision = {"type": body.decision}
        if body.decision == "reject":
            decision["message"] = "用户拒绝预订，请停止下单。"
        return await invoke(body, Command(resume={"decisions": [decision]}), user)

    @app.post("/chat/stream")
    async def stream(body: Chat, user: str = Depends(identify)):
        async def events():
            try:
                async with session(body, user) as config:
                    yield sse("start", {"thread_id": body.thread_id})
                    with tracing_context(enabled=False):
                        async for chunk, meta in agent.astream(
                            {"messages": [("user", body.message)]}, config, stream_mode="messages"
                        ):
                            if isinstance(chunk, AIMessageChunk) and chunk.text:
                                yield sse("delta", {"text": chunk.text})
                    state = await agent.aget_state(config)
                    final = response(body.thread_id, state.values["messages"], state.interrupts)
                    yield sse("approval" if state.interrupts else "done", final)
            except HTTPException as exc:
                yield sse("error", {"code": exc.status_code, "detail": exc.detail})
            except Exception:
                yield sse("error", {"code": 500, "detail": "执行失败"})

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    return app
