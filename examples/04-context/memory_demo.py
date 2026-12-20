"""比较同一个文件存在时，配置 memory 前后的模型输入。"""

from pathlib import Path

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

ROOT = Path(__file__).resolve().parent / "memory"


class MemoryProbe(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, **kwargs):
        for msg in messages:
            if msg.type == "system":
                memory = msg.text.partition("<agent_memory>")[2].partition("</agent_memory>")[0]
                print("系统消息中的记忆：", memory.strip() or "无")
            elif msg.type == "human":
                print("用户消息：", msg.text)
        return super()._generate(messages, **kwargs)


def run(sources):
    print(f"\n=== memory={sources} ===")
    agent = create_deep_agent(
        model=MemoryProbe(responses=[AIMessage(content="离线占位回复")]),
        system_prompt="你是旅行助手。",
        backend=FilesystemBackend(root_dir=ROOT, virtual_mode=True),
        memory=sources,
    )
    agent.invoke({"messages": [("user", "帮我安排北京三日游。")]})


if __name__ == "__main__":
    run(None)
    run(["/travel.md"])
