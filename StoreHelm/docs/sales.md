# Sales 销售分析设计

StoreHelm 通过 [Sales 模块](../src/storehelm/modules/sales/__init__.py) 接入四个只读 MCP 工具。简单查询可直接调用工具，经营分析按需加载 [sales](../src/storehelm/skills/sales/SKILL.md)。每次模型调用时，公共中间件在系统提示词中提供当前北京时间和星期。

## 1. 从经营诊断出发

商家问「上周销售额为什么降了？」时，先确认销售额是否真的下降，再检查畅销商品中有哪些值得关注的变化。销售数据能定位变化的对象和时间，缺货、流量或文案是否导致下降还需要同期证据。

| 商家的问题 | Agent 如何获取证据 |
|---|---|
| 上周卖了多少钱？ | 只查全店概览，说明统计日期 |
| 哪些商品卖得最多？ | 直接按销售件数查商品榜 |
| 上周全店销售额为什么下降？ | 确认比较基准，分别查两次概览，确认下降后查趋势，按需比较两期畅销商品。若整体持平或增长，纠正前提，按需调查局部下降 |
| 是哪天开始降的？ | 查全店及重点商品的逐日趋势，对齐两期日期，区分单日波动和持续下滑 |
| 这款商品哪个颜色卖得好？ | 用 Product 定位商品，取详情中的 SKU ID 和规格，批量查销量。相同颜色有多个尺码时按颜色合计 |
| 哪些 SKU 需要补货？ | 待 Inventory 接入后，由库存模块提供候选 SKU 和可用库存，Sales 批量提供同期销量。仅凭商品榜无法覆盖低销量或零销量 SKU |

经营诊断规则放在 `src/storehelm/skills/sales/SKILL.md`。Skill 指导模型选择下一步，不保证固定调用顺序。不为单个报表单独创建 Skill。

**按意图确定周期**

- 「上周经营情况如何」只查上周概览，按需补充畅销商品或每日趋势。没有比较基准时不判断表现好坏。
- 「上周比上上周如何」已明确两期，分别查询两次全店概览即可。
- 「最近生意为什么差了」若上下文无法确定分析范围或比较基准，先追问，例如「你想看哪段时间，和哪段时间比？」。大促可给出去年同期、活动前等选项。已明确的日期无需重复确认。

**如何调查商品表现**

- 已知商品时，分别用同一个 `family_id` 查询两个周期的趋势。已知 SKU 时，分别用相同的 `product_ids` 查询两期销量。无需先查榜单。
- 未指定商品时，先查全店趋势定位变化时间。需要调查商品时，分别查询两期畅销榜，使用相同的排序指标，按 `family_id` 匹配。优先核实销售额较高且排名明显变化的商品。
- 例如一款鞋上期销售额 1.5 万元，本期没进前十。先查该商品本期趋势，若合计 8000 元，才能报告减少 7000 元。未上榜不能直接记为零。
- 榜单截断时，结论只覆盖已核实的候选商品。若用户要求找出全店降额最大的商品，说明现有榜单无法保证全店排名。

**诊断完成条件**

- 全店变化诊断要注明本期、对比期和整体差额。解释具体商品的变化时，引用已核实的两期数据。只有全店汇总时不能声称已定位到商品。
- 只在问题需要时追查日期、规格或商品资料。已知商品可直接查询其趋势。只问数值时不展开诊断。
- 工具失败或证据不足时，明确哪些问题尚未查清。商家明确要求修改商品资料时，沿用 Product 的提案和审批流程。

## 2. 统计口径与数据归属

单店、单币种。只统计 `status = 'shipped'` 的订单，按 `shipped_at` 归期。销售额指已出库商品成交额，不代表扣除退款、成本后的净收入。

- 四个工具都要求 `start_date` 和 `end_date`，格式为 `YYYY-MM-DD`。按北京时间包含首尾两天，Go 查询区间为首日零点至结束日次日零点，右端不含。响应的 `period` 返回实际起止日期。
- Agent 根据运行时提供的北京时间解析相对日期。包含今天时说明当天尚未结束。
- 每次调用只查询一个周期。需要比较时，Agent 分两次传入本期和对比期的日期，Go 不自动推算对比期。周期长度不同时注明天数，区分总额变化和日均变化。
- Go 负责单期聚合和平均订单金额。第一版由 LLM 直接根据工具结果计算差额、变化率、占比和日均值，不新增计算工具。差额为本期值减去对比期值，变化率为差额除以对比期值再乘以 100%。分母为零时不报告比率，缺失值不能当作零。
- 销售额为 `SUM(quantity × unit_price)`，精确计算，金额以两位小数字符串返回。销量为件数之和，订单量按订单 ID 去重，平均订单金额为销售额除以订单量，无订单时为 `null`。
- `family_id` 对应商品主记录 ID，`product_id` 对应具体 SKU ID。商品排行按成交时的 `family_id` 聚合，用 `ANY_VALUE(d.product_name)` 直接返回组内任一名称。改名不拆分销量，展示名称不保证最新。

现有 [sales.sql](../../commerce-go/migrations/sales.sql) 已有订单和明细两张表。[product.sql](../../commerce-go/migrations/product.sql) 中的 `product.id` 指向 SKU，`product_family.id` 指向商品族。沿用逻辑关联，不加物理外键。

### sales_orders 订单表

每行一张订单，第一版沿用整单同仓、一次出库的假设。

| 字段 | MySQL 类型 | 用途 |
|---|---|---|
| id | BIGINT UNSIGNED | 自增主键 |
| order_no | VARCHAR(64) | 唯一订单号 |
| warehouse_id | BIGINT UNSIGNED | 履约仓库 ID |
| status | VARCHAR(16) | pending 待出库、shipped 已出库、cancelled 已取消 |
| created_at | DATETIME | 下单时间 |
| shipped_at | DATETIME，可空 | 统计时间。已出库的模拟订单必须填写 |

### sales_order_details 订单明细表

每行代表一张订单中的一个 SKU。沿用 `(order_id, product_id)` 唯一约束和数量大于零的检查。

| 字段 | MySQL 类型 | 用途 |
|---|---|---|
| id | BIGINT UNSIGNED | 自增主键 |
| order_id | BIGINT UNSIGNED | 对应订单 |
| product_id | BIGINT UNSIGNED | 成交 SKU 的 ID |
| quantity | BIGINT | 保留现有正数约束，表示销售件数 |
| unit_price | DECIMAL(12,2) UNSIGNED | 成交单价。目录调价后仍能还原历史销售额 |
| family_id | BIGINT UNSIGNED | 成交时所属商品族 ID |
| product_name | VARCHAR(255) | 写入销售明细时保存成交时的商品族名称，模拟订单也需填写 |
| category | VARCHAR(64) | 成交时所属品类 |

保留仓库和品类字段，本版不开放仓库筛选或品类排行。销售表独立建表，库存流水的关联字段留在 [inventory.sql](../../commerce-go/migrations/inventory.sql)。缺少 `product_name` 的旧库先添加可空列，按 `family_id` 用当前商品族名称回填，已删除商品填空字符串，最后将列改为非空。旧记录无法还原真实成交名称。

## 3. 四个只读工具

以下参数均在起止日期之外。Go 路由统一以 `/api/v1/sales` 为前缀。

| Go GET 路由 | MCP 工具 | 其他参数 |
|---|---|---|
| `/overview` | `get_sales_overview` | 无 |
| `/trend` | `get_sales_trend` | 可选 `family_id` 或 `product_id`，每次最多 90 个自然日 |
| `/products` | `list_product_sales` | `sort_by` 默认 `revenue`，`limit` 默认 10，范围 1 至 25 |
| `/skus` | `get_sku_sales` | 必填 `product_ids`，每次 1 至 50 个 SKU ID |

概览与商品排行不限制统计天数。趋势超过 90 天时，Agent 按连续、不重叠的日期分段查询。SKU 超过 50 个时先去重再分批查询。Go 校验参数，MCP 工具声明相同约束，越界返回参数错误，不静默截断。

商品排行按 `family_id` 升序打破并列。数据库完成全量排序后取 `limit + 1` 行判断 `has_more`，只返回前 `limit` 行。若用户要求超过 25 名，说明榜单范围，不把部分结果当作全量。

### 3.1 全店概览

只返回请求周期的全店汇总。无 `compare_previous` 参数，不附带对比期和变化率。需要对比时，Agent 用两组日期分别调用。

```json
{
  "period": {"start_date": "2026-12-07", "end_date": "2026-12-13"},
  "revenue": "80000.00",
  "orders": 800,
  "units_sold": 1050,
  "average_order_value": "100.00"
}
```

### 3.2 每日趋势

不传 ID 查全店，传 `family_id` 查商品，传 `product_id` 查 SKU。两者同时传入返回参数错误。固定按日升序返回，移除周、月粒度。查询成功但没有成交的日期补零。

```json
{
  "period": {"start_date": "2026-12-07", "end_date": "2026-12-08"},
  "items": [
    {"date": "2026-12-07", "revenue": "3200.00", "orders": 32, "units_sold": 48},
    {"date": "2026-12-08", "revenue": "0.00", "orders": 0, "units_sold": 0}
  ]
}
```

### 3.3 单期商品排行

`GET /api/v1/sales/products?start_date=2026-12-07&end_date=2026-12-13&sort_by=units_sold&limit=1`

只统计本期有成交的商品。按 `family_id` 聚合，`sort_by` 仅支持 `revenue`（销售额）和 `units_sold`（销售件数），固定降序。每行返回 `family_id`、`name`、`revenue` 和 `units_sold`。

```json
{
  "period": {"start_date": "2026-12-07", "end_date": "2026-12-13"},
  "items": [
    {"family_id": 1001, "name": "轻便运动鞋", "revenue": "8000.00", "units_sold": 80}
  ],
  "has_more": true
}
```

### 3.4 指定 SKU 批量统计

MCP 接收 `product_ids=[101,102]`，HTTP 使用重复查询参数。

`GET /api/v1/sales/skus?start_date=2026-12-07&end_date=2026-12-13&product_ids=101&product_ids=102`

只按指定的正整数 SKU ID 查询本期已出库明细，不校验当前商品目录。按请求中 ID 首次出现的顺序返回，每个 ID 一行。已删除 SKU 的历史销售记录仍计入统计。查询成功但没有匹配记录时，件数返回 0，销售额返回 `"0.00"`。零值无法区分 ID 不存在和本期无成交，Agent 需要确认 SKU 身份时应查 Product。

```json
{
  "period": {"start_date": "2026-12-07", "end_date": "2026-12-13"},
  "items": [
    {"product_id": 101, "units_sold": 120, "revenue": "12000.00"},
    {"product_id": 102, "units_sold": 0, "revenue": "0.00"}
  ]
}
```

## 4. 实现边界

沿用 [Go 分层约定](../../commerce-go/AGENTS.md)。Handler 绑定参数，DTO 定义请求和响应。Service 转换查询日期、计算平均订单金额，按日期补齐趋势，按请求顺序为无出库记录的 SKU 补零。Repo 接口定义在 `internal/repo/sales.go`，查询实现在 `internal/data/sales.go`。

| 方法 | 数据职责 |
|---|---|
| `SalesRepo.GetOverview` | 仅汇总请求周期内的全店数据 |
| `SalesRepo.GetTrend` | 在指定范围内按日聚合，可限定商品或 SKU |
| `SalesRepo.ListProductSales` | 按本期销售额或件数返回商品排行 |
| `SalesRepo.GetSKUSales` | 在指定周期内按 SKU ID 批量聚合，不逐个查询 |

SalesService 只依赖 SalesRepo。四个接口都只查询销售订单和销售明细，不访问商品目录。

[MCP 服务](../../mcp-server/AGENTS.md) 在 `tools/sales.py` 声明四个只读工具，通过 `go_client.py` 调用 Go。返回结构化数据，区分参数错误、上游失败和有效空结果。StoreHelm 在 `modules/sales/__init__.py` 选择这四个工具，在 [bootstrap.py](../src/storehelm/bootstrap.py) 注册，无需新增销售审批或状态字段。

## 5. 销售结果展示

销售查询成功后，[销售中间件](../src/storehelm/modules/sales/middleware.py) 将本次查询的 `tool_call_id` 作为 `source_id` 写入模型可见的结果首行。模型按需复制该编号调用 `present_sales`。编号必须唯一对应一次查询和一条同名工具的成功结果。核对编号后仍无法匹配时，用现有数据作文字回答。

概览、趋势、商品榜和 SKU 统计分别展示为指标卡片、折线图、横向柱状图和表格。趋势必须选择 `revenue`、`orders` 或 `units_sold`，商品榜沿用查询时的排序指标。多期结果分别展示，变化率和推算写在回答中。

数据从当前会话的 `ToolMessage.artifact.structured_content` 读取。展示工具通过 SSE 的 `ui` 事件发送组件，展示消息只保存原消息 ID 和显示参数。会话快照用原消息恢复图表。摘要压缩移除原消息后，旧图表不再回放，需要再次查询。没有额外缓存或数据库表。

## 6. 实施后验收

| 场景 | 预期结果 |
|---|---|
| 跨日、取消、待出库、一单多 SKU | 仅统计已出库订单，首日零点计入，结束日次日零点排除，订单不重复 |
| 单期无成交 | 概览金额与数量为零，平均订单金额为 null，趋势补零 |
| 全店概览与对比 | 单期只查询一次，明确对比时查询两次。基准不明确时先追问 |
| LLM 计算 | 销售额从 10000 元降至 8000 元，回答减少 2000 元、下降 20%。从 0 元增至 8000 元，只报告增加 8000 元，不给出增长率 |
| 数量边界 | 商品榜单省略 limit 返回至多 10 条，25 合法，0 和 26 拒绝。趋势 90 天、SKU 50 个合法，超限报错 |
| 非连续对比期 | 两个双十一之间的订单不计入任一周期 |
| 商品仅在一期上榜 | 通过该商品的趋势核实另一期数据，不把未上榜当成零成交 |
| 两期榜单均有截断 | 只比较已核实商品，不宣称已找到全店最大降额 |
| 已指定 SKU 对比 | 两次查询使用相同 SKU ID，日期分别对应用户指定的周期 |
| 同一商品有多个成交名称 | 只返回一行，金额和销量合并，名称来自该组明细 |
| 并列或截断、商品调价或删除 | 顺序稳定，has_more 正确，历史金额和商品 ID 保留 |
| SKU 有成交、重复、已删除或未收录 | 按首次出现顺序去重，已删除 SKU 仍返回历史销量，无匹配记录补零。非正 ID 返回参数错误，查询失败不能补零 |
| HTTP 与 MCP 联调 | 对照四个工具的参数、日期、金额、错误和数组编码，旧排行入口已移除 |
| Agent 诊断 | 用至少 90 天模拟订单验证增长、下滑和突增。核对回答证据与调用参数，不要求固定调用次数。工具失败时不编造原因 |
