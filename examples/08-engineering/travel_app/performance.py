"""单进程、同步演示。单价均为虚构的人民币元 / 百万 Token。"""

from collections import OrderedDict, deque
from dataclasses import dataclass, field
from decimal import Decimal
from threading import Lock
from time import monotonic

from langchain.agents.middleware import AgentMiddleware, ModelResponse
from langchain_core.messages import AIMessage, HumanMessage

FAQ = "什么是住宿费？"
PRICES = {"fast": (Decimal("1"), Decimal("2")), "pro": (Decimal("5"), Decimal("10"))}


class RateLimited(Exception):
    def __init__(self, retry_after):
        self.retry_after = retry_after
        super().__init__(f"请在 {retry_after:.1f} 秒后重试")


class SlidingWindow:
    def __init__(self, limit, seconds=60, clock=monotonic):
        if limit < 1 or seconds <= 0:
            raise ValueError("限额和窗口必须大于零")
        self.limit, self.seconds, self.clock = limit, seconds, clock
        self.timestamps = deque()
        self.lock = Lock()

    def acquire(self):
        with self.lock:
            now = self.clock()
            while self.timestamps and self.timestamps[0] <= now - self.seconds:
                self.timestamps.popleft()
            if len(self.timestamps) >= self.limit:
                raise RateLimited(self.timestamps[0] + self.seconds - now)
            self.timestamps.append(now)


@dataclass
class Meter:
    user: str
    calls: int = 0
    hits: int = 0
    inputs: int = 0
    outputs: int = 0
    unknown: int = 0
    cost: Decimal = Decimal("0")
    routes: list[str] = field(default_factory=list)

    def record(self, route, usage):
        self.calls += 1
        if not usage or not {"input_tokens", "output_tokens"} <= usage.keys():
            self.unknown += 1
            return
        i, o = usage["input_tokens"], usage["output_tokens"]
        self.inputs += i
        self.outputs += o
        price_in, price_out = PRICES[route]
        self.cost += (i * price_in + o * price_out) / 1_000_000


class ModelPolicy(AgentMiddleware):
    def __init__(self, fast, pro, *, route=True, cache=True, clock=monotonic, rpm=10):
        self.models = {"fast": fast, "pro": pro}
        self.route, self.cache, self.clock = route, cache, clock
        self.limiter = SlidingWindow(rpm, clock=clock)
        self.entries = OrderedDict()
        self.lock = Lock()

    def wrap_model_call(self, request, handler):
        meter = request.runtime.context
        messages = request.messages
        simple = (len(messages) == 1 and isinstance(messages[0], HumanMessage)
                  and messages[0].content == FAQ)
        route = "fast" if self.route and simple else "pro"
        meter.routes.append(route)
        key = (meter.user, route, "faq-v1", FAQ)
        if self.cache and simple:
            with self.lock:
                saved = self.entries.get(key)
            if saved and saved[0] > self.clock():
                meter.hits += 1
                return ModelResponse(result=[AIMessage(content=saved[1])])

        self.limiter.acquire()
        response = handler(request.override(model=self.models[route]))
        message = response.result[-1]
        meter.record(route, getattr(message, "usage_metadata", None))
        if (self.cache and simple and isinstance(message, AIMessage) and message.text
                and not message.tool_calls and not message.invalid_tool_calls):
            with self.lock:
                self.entries[key] = (self.clock() + 60, message.text)
                self.entries.move_to_end(key)
                if len(self.entries) > 128:
                    self.entries.popitem(last=False)
        return response
