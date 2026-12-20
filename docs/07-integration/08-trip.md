# 7.8 综合实践｜企业差旅助手

任务为一人从上海到杭州出差两天一晚，预算 1000 元，无统一供餐。查询模拟天气和往返车次，检索公司制度，按上限估算费用并导出 Excel。

## 1. 先运行本地演示

在项目根目录执行。无需 Docker、模型 Key 或额外安装。

```bash
uv run --locked --offline python examples/07-integration/trip_assistant.py --local-report
```

查看终端最后的 [Excel] 路径。每次运行在 workspace/07-sandbox/ 下创建独立的 trip- 目录。打开 trip.xlsx，核对下表。

| 项目 | 单价与数量 | 预计金额（元） | 依据 |
| --- | --- | ---: | --- |
| 往返高铁 | 100 × 2 次 | 200 | MCP 单程报价和二等座制度 |
| 住宿 | 400 × 1 晚 | 400 | hotel.md / 杭州住宿 |
| 市内交通 | 80 × 2 天 | 160 | expenses.md / 杭州市内交通 |
| 伙食补助 | 100 × 2 天 | 200 | expenses.md / 杭州伙食补助 |
| 合计 | | 960 | 预算还剩 40 元 |

住宿与市内交通按上限估算，实际报销还要看凭证。所有制度、天气、班次和报价均为教学模拟。

## 2. 打开沙箱执行

按 [7.7](07-sandbox.md) 检查 Docker 和本地 python:3.12-slim 镜像。然后去掉 --local-report。

```bash
uv run --locked --offline python examples/07-integration/trip_assistant.py
```

```text
Deep Agent
├─ MCP Client → get_weather、get_train → 杭州有雨，去程 08:00，返程 18:00
└─ search_policy → 住宿、市内交通、伙食、城际交通制度
          ↓
assemble 核验工具回执，提取金额和出处
          ├─ 缺资料 → 停止，未创建沙箱
          └─ 资料完整 → 启动任务级沙箱
                         ↓
              上传 input.json 和固定报表脚本
                         ↓
              python3 /work/report.py
                         ↓
              下载 trip.xlsx → 清理容器 → 保存到宿主机
```

7.7 在创建 Agent 前启动容器。这里把容器生命周期缩短到生成报表这一步。模型没有 Docker 或任意 Shell 权限。--local-report 明确选择在本机调用固定报表函数，不执行模型生成的代码。默认容器模式失败时不会自动切换到本地。

## 3. 切换向量检索和真实模型

三个选项独立组合。

| 选项 | 默认 | 开启后 |
| --- | --- | --- |
| --backend vector | 7.6 的文本匹配 | 7.5 的 BGE + Qdrant，需先建库 |
| --live | 离线模型按预设发出工具请求 | 方舟模型自主选择工具和检索词，可能产生费用 |
| --local-report | Docker 内生成报表 | 本机执行固定 Python 函数 |

完整模式需要 2.2 的方舟配置、7.5 的索引和 7.7 的镜像。工具回执和制度原文会传入方舟。

```bash
uv run --locked python examples/07-integration/trip_assistant.py --backend vector --live
```

真实模型可能漏查条款。即使模型给出金额，程序也只读取成功的 ToolMessage。缺少杭州天气、二等座条款、票价或任一预算标准时停止。金额解析匹配样例制度的固定措辞，修改字段格式后需要同步调整。报表行程是固定模板，模型建议单独打印。

## 4. 对照代码学习

1. [travel_server.py](../../examples/07-integration/travel_server.py) 复用天气服务并发布 get_train。
2. [trip_assistant.py](../../examples/07-integration/trip_assistant.py) 的 collect 将 MCP 工具和 search_policy 一起注册，assemble 核验结果，export 决定报表运行位置。
3. [trip_report.py](../../examples/07-integration/trip_report.py) 使用 Python 标准库写入 Excel 的工作表与数字单元格。

可以把 [住宿制度](../../examples/07-integration/policies/hotel.md) 的杭州上限临时改为 450 元，重新运行第一条命令。合计应为 1010 元，余额为 -10 元。练习后恢复原值。使用向量检索时每次修改文件后需重新建库。

## 5. 从源码判断谁决定查什么、谁决定出表

```mermaid
flowchart TD
    A["collect 注册工具并启动 Agent"] --> B["MCP 查询天气和车次"]
    A --> C["search_policy 检索制度"]
    B --> D["筛选成功的 ToolMessage"]
    C --> D
    D --> E{"assemble 能核实票价和全部条款吗？"}
    E -->|否| F["报错，停止出表"]
    E -->|是| G["提取单价与数量"]
    G --> H{"指定 local-report 吗？"}
    H -->|是| I["本机执行固定报表函数"]
    H -->|否| J["沙箱内执行报表脚本"]
```

在 trip_assistant.py 依次看三个断点。

| 断点 | 检查变量 | 示例故障 |
| --- | --- | --- |
| collect 第 39 行起 | 返回的成功回执中是否有 get_train 和 search_policy | 工具未注册、模型未请求，或调用失败 |
| assemble 第 49 行起 | rules 的标题、来源、原文和金额 | 找到制度但标题或金额格式不匹配 |
| export 第 82 行起 | data 中的明细和 local 开关 | 已完成核算但沙箱未启动或报表写入失败 |

离线模型预设了六个请求。真实模型自行决定请求数量和检索词。无论哪种模式，程序都从工具回执提取金额，模型自然语言中的合计不会直接写入 Excel。图中两条查询分支表示数据依赖，不保证真实模型总在同一轮发出请求。

[上一节 7.7](07-sandbox.md) · [第七阶段目录](README.md) · [学习路线](../../README.md) · [下一阶段 08 工程化](../08-engineering/README.md)
