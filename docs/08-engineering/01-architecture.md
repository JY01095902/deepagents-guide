# 8.1 项目架构设计

从 7.8 的差旅助手中选取一个场景，核对单人单晚酒店费用。目标是能独立替换模型、制度来源和请求入口，同时复用同一套计算规则。

## 1. 先跑通三个请求

在项目根目录执行，无需安装新依赖或配置模型密钥。

```bash
uv run --locked --offline python examples/08-engineering/main.py
uv run --locked --offline python examples/08-engineering/main.py --city 上海 --amount 460
uv run --locked --offline python examples/08-engineering/main.py --city 北京 --amount 460
```

| 城市 | 示例制度 | 预期结果 |
| --- | --- | --- |
| 杭州 | 上限 400 元 | 超出 60 元 |
| 上海 | 上限 500 元 | 超出 0 元 |
| 北京 | 无条款 | 无法核算 |

默认由离线模型根据命令行参数构造工具请求并回显工具结果。Deep Agent 执行图、工具、制度查询和金额计算真实运行。离线模型没有理解自然语言的能力。

## 2. 按职责看目录

[示例根目录](../../examples/08-engineering/) 沿用项目现有 Python 环境。先用一个包容纳单一业务，等工具或智能体增多再把对应模块拆为子包。

```text
examples/08-engineering/
├── main.py                 命令行入口，组装依赖
├── travel_app/
│   ├── __init__.py
│   ├── config.py           读取、校验方舟配置
│   ├── models.py           构造离线模型或方舟模型
│   ├── policies.py         按城市查询示例制度
│   ├── domain.py           制度数据结构、超额计算
│   ├── tools.py            把查询和计算包装成 check_hotel
│   ├── agent.py            注册工具、模型和系统提示
│   └── service.py          接收问题，调用 Agent，提取回答
└── tests/
    └── test_hotel.py       验证金额边界、制度替换和未知城市
```

## 3. 分开看启动和请求

启动时只有 [main.py](../../examples/08-engineering/main.py) 选择具体实现。传入 lookup 函数本身，等工具收到城市后再查询。

```python
model = ark_model(ArkConfig.load()) if args.live else offline_model(args.city, args.amount)
agent = build_agent(model, lookup)
```

请求进入后，默认演示路径如下。

```text
main.py → service.ask(agent, question)
             ↓
          agent.invoke → 模型提出 check_hotel("杭州", 460)
                           ↓
                        tools.py
                           ├─ lookup("杭州") → HotelPolicy(400, 来源)
                           └─ excess(460, 400) → 60
                           ↓
                        ToolMessage → 模型回答 → service 返回文本
```

[domain.py](../../examples/08-engineering/travel_app/domain.py) 只处理数值和制度数据，完全不依赖模型或数据库。即使以后增加网页表单，前端提交的房费也可以复用同一函数。涉及真实报销审批时，服务端应直接校验结构化输入并执行规则，不能只信任模型生成的文字。

## 4. 动手理解依赖注入

假设财务部把杭州住宿上限从 400 元改为 450 元。在 [测试文件](../../examples/08-engineering/tests/test_hotel.py) 中，测试提供另一个查询函数。

```python
def updated(city):
    return HotelPolicy(450, "测试制度") if city == "杭州" else None

agent = build_agent(offline_model("杭州", 460), updated)
```

[agent.py](../../examples/08-engineering/travel_app/agent.py) 把查询函数传给 [make_hotel_tool](../../examples/08-engineering/travel_app/tools.py)。工具只约定输入城市、返回 HotelPolicy 或 None。这个过程就是依赖注入。运行以下测试检查换源前后的结果是否分别为 60 元和 10 元。

```bash
.venv/bin/python -m unittest discover -s examples/08-engineering/tests -t examples/08-engineering -v
```

## 5. 可选，切换真实模型

沿用 2.2 的 ARK_MODEL、ARK_BASE_URL 和 ARK_API_KEY。仅 --live 模式读取配置，系统环境变量优先于项目根目录的 .env。缺少配置时只提示变量名。不要将密钥写入代码或日志。

```bash
uv run --locked python examples/08-engineering/main.py --live --city 杭州 --amount 460
```

会调用方舟并可能产生费用。模型自主决定是否调用工具，制度仍来自教学数据。

## 6. 后续需求应该改哪里？

| 需求 | 改动位置 |
| --- | --- |
| 将制度改为数据库查询 | 新增满足 lookup(city) 约定的实现，在 main.py 组装 |
| 从 7.6 的 RAG 获取条款 | 在适配层核对城市、单位、来源并转换为 HotelPolicy；依据不足返回 None |
| 新增交通费核算 | 在 domain.py 加计算规则，在 tools.py 包装并在 agent.py 注册 |
| 增加调用限制、重试 | 在 agent.py 构建 Agent 时配置 middleware |
| 增加 HTTP 接口 | 8.7 新建 API 入口，复用服务层。异步请求采用 ainvoke |
| 引入 7.8 的 MCP 和沙箱 | 在应用启动和关闭时管理 MCP 连接，按任务创建并清理沙箱 |

本节是可测试的单进程骨架。多用户鉴权、持久化、监控和部署由后续章节逐步补齐。

[第八阶段目录](README.md) · [学习路线](../../README.md) · [下一节 8.2 Logging](02-logging.md)
