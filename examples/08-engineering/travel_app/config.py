import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values


@dataclass(frozen=True)
class ArkConfig:
    model: str
    base_url: str
    api_key: str = field(repr=False)

    @classmethod
    def load(cls):
        root = Path(__file__).resolve().parents[3]
        values = {**dotenv_values(root / ".env"), **os.environ}
        names = ("ARK_MODEL", "ARK_BASE_URL", "ARK_API_KEY")
        missing = [name for name in names if not values.get(name)]
        if missing:
            raise ValueError("缺少配置 " + ", ".join(missing))
        return cls(*(values[name] for name in names))


@dataclass(frozen=True)
class SmithConfig:
    api_key: str = field(repr=False)
    project: str = "deepagents-demo"
    endpoint: str | None = None
    workspace_id: str | None = None

    @classmethod
    def load(cls):
        root = Path(__file__).resolve().parents[3]
        values = {**dotenv_values(root / ".env"), **os.environ}
        key = values.get("LANGSMITH_API_KEY")
        if not key:
            raise ValueError("缺少 LANGSMITH_API_KEY，请配置后重试或使用 --trace local")
        return cls(key, values.get("LANGSMITH_PROJECT") or "deepagents-demo",
                   values.get("LANGSMITH_ENDPOINT") or None,
                   values.get("LANGSMITH_WORKSPACE_ID") or None)
