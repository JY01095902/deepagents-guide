# 2.2 在火山方舟接入 DeepSeek Flash

沿用 [2.1](01-environment.md) 的环境。完成第 1～3 步即可，无需开通联网搜索。运行示例会发起真实请求，可能产生费用。

## 1. 填写项目根目录的 .env

在[火山方舟控制台](https://console.volcengine.com/ark)获取 API Key，并确认账号已开通目标模型。参考[方舟密钥配置](https://www.volcengine.com/docs/82379/1399008)。

在 macOS 终端执行：

```sh
cd ~/Developer/projects/personal/deepagents-demo &&
touch .env &&
open -e .env
```

把下面三行写入文件，替换第一行的占位文字，按 ⌘S 保存。已有同名变量时修改原行。无需填写 OpenAI 密钥，不要分享或提交密钥。

```dotenv
ARK_API_KEY=替换为方舟密钥
ARK_BASE_URL=https://ark.cn-beijing.volces.com/api/v3
ARK_MODEL=deepseek-v4-1-flash-economy-261214
```

模型 ID 沿用你提供的示例。如果控制台显示不同，请复制控制台示例中的 model 值。地址末尾不要再加 /responses。

## 2. 验证普通对话（无需联网搜索）

在同一个终端整段执行，包含最后一行 PY。

```sh
uv run --locked python - <<'PY'
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(".env", override=True)
client = OpenAI(api_key=os.environ["ARK_API_KEY"], base_url=os.environ["ARK_BASE_URL"])
response = client.responses.create(
    model=os.environ["ARK_MODEL"],
    input="只回答城市名：明天去上海需要带伞吗？",
)
print(response.output_text)
PY
```
预期输出“上海”。继续第 3 步。

## 3. 验证 Deep Agents 能否调用模型

仍在项目根目录执行。这一步只测试模型与 Agent 的接入，不启用方舟联网搜索。

```sh
uv run --locked python - <<'PY'
import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from deepagents import create_deep_agent

load_dotenv(".env", override=True)
model = ChatOpenAI(
    api_key=os.environ["ARK_API_KEY"],
    base_url=os.environ["ARK_BASE_URL"],
    model=os.environ["ARK_MODEL"],
    use_responses_api=True,
    max_retries=0,
)
agent = create_deep_agent(model=model)
result = agent.invoke({"messages": [{"role": "user", "content": "只回答城市名：明天去上海需要带伞吗？"}]})
print(result["messages"][-1].text)
PY
```

预期输出“上海”。至此模型接入测试完成。

## 可选：单独测试方舟联网搜索

仅在已开通联网搜索且接受相关费用时，才在项目根目录整段执行，包含最后一行 PY。

```sh
uv run --locked python - <<'PY'
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(".env", override=True)
client = OpenAI(api_key=os.environ["ARK_API_KEY"], base_url=os.environ["ARK_BASE_URL"])
response = client.responses.create(
    model=os.environ["ARK_MODEL"],
    input="请联网查询北京今天的天气，注明日期和来源。",
    tools=[{"type": "web_search", "max_keyword": 2}],
)
print([item.type for item in response.output])
print(response.output_text)
PY
```

看到回答说明接口可用。检查第一行是否出现 `web_search_call`，仅凭天气文本无法确认发生过搜索。配置工具后，模型可自行决定是否使用。

## 常见问题

| 现象 | 操作 |
| --- | --- |
| KeyError: ARK_API_KEY | 确认终端在项目根目录，且 .env 已保存 |
| 401 | 检查使用的是方舟 API Key，重新复制完整密钥 |
| 404 且提示 not activated web search | 账号未开通联网搜索。跳过可选测试，使用第 2 步不带 tools 的代码 |
| 404 且提示模型不可用 | 核对北京区域、模型开通状态和控制台示例的 model 值 |
| 第 2 步成功，第 3 步报 400 | 查看报错中的参数名，核对该模型对 Responses API、自定义函数工具及请求字段的支持。普通对话成功不能证明 Agent 工具兼容 |

[方舟 Responses API 参数](https://docs.volcengine.com/docs/ark/list-model-responses-api?lang=zh) · [上一节](01-environment.md) · [快速入门目录](README.md) · [下一节](03-first-agent.md)
