"""单行 JSON 日志。仅记录选定的运行元数据。"""

import json
import logging
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from langchain.agents.middleware import AgentMiddleware

logger = logging.getLogger("travel_app.events")
logger.addHandler(logging.NullHandler())
logger.propagate = False


@dataclass(frozen=True)
class RequestContext:
    request_id: str = field(default_factory=lambda: uuid4().hex)


class JsonFormatter(logging.Formatter):
    def format(self, record):
        event = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "event": record.getMessage(),
            **record.fields,
        }
        return json.dumps(event, ensure_ascii=False)


def configure_logging(stream=None):
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


@contextmanager
def operation(context, name, **metadata):
    fields = {"request_id": getattr(context, "request_id", None), **metadata}
    logger.info(name + ".start", extra={"fields": fields})
    start = perf_counter()
    outcome = {}
    try:
        yield outcome
    except Exception as exc:
        outcome["error_type"] = type(exc).__name__
        raise
    finally:
        failed = "error_type" in outcome or outcome.get("tool_status") == "error"
        logger.log(logging.ERROR if failed else logging.INFO,
                   name + (".error" if failed else ".end"),
                   extra={"fields": {**fields, **outcome,
                                     "duration_ms": round((perf_counter() - start) * 1000, 2)}})


class LoggingMiddleware(AgentMiddleware):
    def wrap_model_call(self, request, handler):
        model = getattr(request.model, "model_name", None) or type(request.model).__name__
        with operation(request.runtime.context, "model", model=model) as log:
            response = handler(request)
            message = response.result[-1] if response.result else None
            log["tool_calls"] = len(getattr(message, "tool_calls", []))
            usage = getattr(message, "usage_metadata", None)
            if usage:
                for key in ("input_tokens", "output_tokens", "total_tokens"):
                    if key in usage:
                        log[key] = usage[key]
            return response

    def wrap_tool_call(self, request, handler):
        call = request.tool_call
        with operation(request.runtime.context, "tool", tool=call["name"],
                       tool_call_id=call["id"]) as log:
            result = handler(request)
            log["tool_status"] = getattr(result, "status", "returned")
            return result
