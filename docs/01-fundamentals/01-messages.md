# 1.1 模型与消息

模型根据本次请求提供的上下文生成回答。以“明天去上海需要带伞吗？”为例，四类消息各有分工。

| 消息 | 示例 |
| --- | --- |
| SystemMessage | 根据天气预报给出出行建议 |
| HumanMessage | 明天去上海需要带伞吗？ |
| AIMessage | 请求查询上海明天的天气 |
| ToolMessage | 降雨概率 80%（模拟结果） |

把这些消息交给模型，它就能结合预报回答“建议带伞”。如果用户接着问“那后天呢？”，程序需要保留或重新提供相关上下文，模型才能知道地点仍是上海。

## 1. 一次请求里有哪些消息

```text
系统指令    你是出行助手，注明预报来源
用户消息    明天去上海需要带伞吗？
   ↓ 第一次请求模型
助手消息    请求 get_weather，参数 city=上海，调用 ID=call-1
工具消息    模拟预报为大雨，关联 call-1
   ↓ 第二次请求模型，带上已有消息和回执
助手消息    模拟预报显示上海有大雨，建议带伞
```

聊天模型根据本轮输入生成输出。AIMessage 可以只有工具请求，正文为空。排查时除了 text，还要看 tool_calls。content 也可能是包含多个内容块的列表。

## 2. 亲手构造消息

在项目根目录执行，不联网。

```bash
.venv/bin/python - <<'PY'
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, ToolMessage
messages = [
    SystemMessage(content="你是出行助手。"),
    HumanMessage(content="明天去上海需要带伞吗？"),
    AIMessage(content="", tool_calls=[
        {"id": "call-1", "name": "get_weather", "args": {"city": "上海"}}
    ]),
    ToolMessage(content="模拟预报为大雨", tool_call_id="call-1"),
]
for m in messages:
    print(m.type, m.text, getattr(m, "tool_calls", []))
PY
```

依次看到 system、human、ai、tool。输入字典 `{"role":"user","content":"你好"}` 进入消息状态后会转换为 HumanMessage。使用 create_agent 的 system_prompt 参数时，系统指令通常在调用模型前加入，仅凭 State 没有 system 无法判断提示词是否生效。

## 3. 追问为什么能接上

直接调用模型时，应用要组织必要历史。使用带 Checkpointer 的 Agent 时，可以在同一 thread_id 下只提交新问题，图从上次状态继续。换会话后若仍需知道用户偏好，参见 [4.5 Store](../04-context/05-store.md)。

---

[章节目录](README.md) · [下一节 · 工具调用](02-tool-calling.md)
