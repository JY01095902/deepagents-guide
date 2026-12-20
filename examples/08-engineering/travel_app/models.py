from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage

from .config import ArkConfig


class DemoModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *args, **kwargs):
        if isinstance(messages[-1], ToolMessage):
            from langchain_core.outputs import ChatGeneration, ChatResult
            answer = AIMessage(content=messages[-1].text)
            return ChatResult(generations=[ChatGeneration(message=answer)])
        return super()._generate(messages, *args, **kwargs)


def offline_model(city, amount):
    call = dict(name="check_hotel", args={"city": city, "amount": amount}, id="hotel-1")
    return DemoModel(responses=[AIMessage(content="", tool_calls=[call])])


def ark_model(config: ArkConfig):
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(model=config.model, base_url=config.base_url, api_key=config.api_key,
                      use_responses_api=True, max_retries=0)
