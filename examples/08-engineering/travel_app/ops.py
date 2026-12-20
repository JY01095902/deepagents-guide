"""8.10 单进程部署入口。"""
import os
from pathlib import Path

from fastapi import HTTPException, Request, Response

from .api import build_app
from .sessions import demo_auth


def create_ops_app():
    limit = int(os.getenv("TRIP_CONCURRENCY", "2"))
    if limit < 1:
        raise ValueError("TRIP_CONCURRENCY 必须为正整数")
    app = build_app(demo_auth(os.getenv("TRIP_ALICE_TOKEN"), os.getenv("TRIP_BOB_TOKEN")),
                    limit=limit)
    drain = Path("/tmp/trip-drain")
    counts = {"requests": 0, "errors": 0, "rejected": 0}

    @app.get("/livez")
    async def live():
        return {"alive": True}

    @app.get("/readyz")
    async def ready():
        if drain.exists():
            raise HTTPException(503, "暂停接收任务")
        return {"ready": True}

    @app.middleware("http")
    async def observe(request: Request, call_next):
        if request.url.path.rstrip("/") not in {"/chat", "/chat/stream", "/resume"}:
            return await call_next(request)
        if drain.exists():
            counts["rejected"] += 1
            return Response(status_code=503)
        counts["requests"] += 1
        try:
            response = await call_next(request)
        except Exception:
            counts["errors"] += 1
            raise
        if response.status_code >= 500:
            counts["errors"] += 1
        return response

    @app.get("/metrics")
    async def metrics():
        lines = ["# TYPE trip_ready gauge", f"trip_ready {int(not drain.exists())}"]
        for key, value in counts.items():
            lines.extend([f"# TYPE trip_{key}_total counter", f"trip_{key}_total {value}"])
        return Response("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")

    return app
