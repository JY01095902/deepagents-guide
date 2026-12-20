"""8.4.1 Studio 专用图。由本地开发服务管理检查点。"""
from deepagents import create_deep_agent

from .models import offline_model
from .policies import lookup
from .tools import make_hotel_tool

graph = create_deep_agent(
    model=offline_model("杭州", 640),
    tools=[make_hotel_tool(lookup)],
    system_prompt="根据住宿制度核算房费。",
)
