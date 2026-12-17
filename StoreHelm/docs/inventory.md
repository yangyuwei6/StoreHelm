# Inventory 库存管理设计

第一版支持库存查询、库存预警、滞销商品分析、补货建议与实际出入库审批。沿用 StoreHelm 的主 Agent、按需加载的 Skill 和人工审批流程。

**第一版只支持单仓。** 保留现有仓库表和 `warehouse_id`。查询库存、分析补货和登记入库时，系统自动使用唯一启用的仓库，商家无需选仓。暂不开发仓库管理和跨仓调拨。

## 1. 从商家的问题出发

| 商家的问题 | Agent 怎么做 |
|---|---|
| 远山徒步背包的松绿色还有多少件？ | 用 Product 找到商品和对应规格，查该 SKU 的库存。只问数量时不查销量 |
| 哪些商品已经没货了？ | 查库存为 0 的 SKU，列出名称、规格和仓库。没有库存记录的 SKU 单独说明 |
| 还有哪些库存不超过 5 件？ | 在 Go 查询时按件数筛选，再分页。区分已缺货和仍有余量 |
| 哪些 SKU 未来 7 天可能缺货？ | 调用 `get_inventory_alerts`，按 `stockout_risk` 筛选，列出预计可售天数 |
| 最近 30 天哪些商品有库存却一件没卖？ | 使用默认滞销条件，列出标有 `slow_mover` 的规格及剩余数量 |
| 今天店铺有哪些事值得关注？ | 沿用经营分析 Skill，按需汇总销售变化、缺货风险、滞销候选和待审批事项，并列出优先处理建议 |
| 上周最畅销的 5 款商品需要补多少？ | 先按上周销量查商品榜，再取各款的 SKU，批量查库存和历史销量，逐个规格给建议 |
| 上周销量下降是因为断货吗？ | 可以报告销量变化和当前库存。仅凭这两项无法确认上周是否断货 |
| 松绿色背包到了 50 件，帮我入库 | 明确 SKU、仓库和数量，生成一条入库提案。商家批准后由程序记账 |
| 帮我补 50 件 | 先确认是计划采购还是已经到货。采购计划不增加实物库存 |

参考 Merchant Agent 对库存预警和变更提案的处理方式。库存按规格管理，建议给出计算依据，写操作必须审批。暂不做采购单、仓间调拨、定时推送、库存预占、历史缺货归因或销售订单自动扣库存。

## 2. Skill 分工与跨模块分析

接入 Inventory 后保留三个 Skill。经营简报由现有的 `sales` 负责，不单独新增简报 Skill。

| Skill | 职责 |
|---|---|
| [product](../src/storehelm/skills/product/SKILL.md) | 定位商品和规格、检查商品资料、生成内容修改提案 |
| [sales](../src/storehelm/skills/sales/SKILL.md) | 复盘销售表现，按需结合库存与商品资料做跨模块诊断，汇总经营简报 |
| [inventory](../src/storehelm/skills/inventory/SKILL.md) | 识别缺货风险与滞销候选、估算补货量，处理商家明确要求的实际出入库提案 |

简单的数量查询直接调用工具。只问销售额时不额外扫描库存。商家要求综合简报时，先确定关注范围，按需复用库存分析规则，用 [Sales](sales.md) 的销售口径和 [Product](product.md) 的商品定位方式。简报列出需要处理的事项、数据依据和建议，不能自动创建或执行变更。

### 2.1 先确定分析范围

- **指定商品或颜色**。通过 `search_products` 定位商品族，再读 `get_product_detail` 的 `variants`。商品族 ID 是 `family_id`，规格 ID 是 `product_id`。同色有多个尺码时，查询可以分别列出，写入前必须确定具体 SKU。
- **指定畅销榜**。调用 `list_product_sales`，按商家要求选销量或销售额。商品榜只决定分析哪些商品，不能把整个商品族的销量分配给每个规格。
- **全店排查**。调用 `get_inventory_alerts`，按 `next_cursor` 翻页。只查了部分页面时说明覆盖范围。

Go 在每页的事务中按 SKU ID 升序分批读取已建账库存，每批最多 50 条，批量关联商品资料和本仓销量。仅返回命中预警的启用 SKU。模型无需逐页获取全部库存及销量。

### 2.2 两种库存预警

第一版同时支持两种预警，由商家主动查询触发。

- **固定数量预警**。商家问「哪些 SKU 库存不超过 5 件」时，调用 `list_inventory(max_qty=5)`，由 Go 在分页前筛选。分开列出已缺货和低库存，不查销量。
- **动态缺货预警**。全店查询用 `get_inventory_alerts` 的 `risk_days` 指定预测天数。Go 根据当前库存和历史销量计算可售天数，库存高于固定阈值的 SKU 也可能命中。

同一 SKU 只返回一次，`alerts` 列出命中的条件。库存为零时只标记已缺货。预警查询失败时可用 `list_inventory` 核实固定数量预警，并说明动态风险尚未核实。

| 指标 | 统计口径 |
|---|---|
| 已缺货 | 已建账且 `on_hand_qty = 0` |
| 低库存 | 仍有库存且不超过用户指定的件数。未指定时按 5 件筛选，回答中说明阈值 |
| 日均销量 | 统计期内已出库件数 ÷ 自然日数，包含没有成交的日期 |
| 预计可售天数 | 当前实物库存 ÷ 日均销量 |
| 未来 N 天缺货风险 | 日均销量大于 0，且当前库存小于或等于 N 天预计需求。库存为零的单独列为已缺货 |
| 建议补货量 | 目标覆盖天数 × 日均销量，减去当前库存，向上取整，最低为 0 |

默认用北京时间截至昨天的最近 30 个完整自然日估算。用户指定统计期时优先按指定周期。询问缺货风险时默认看未来 7 天，询问补货量时默认补足 14 天。预测窗口与备货目标分别说明，不强制每次都算两项。

例如，商家问「松绿色背包未来一周够卖吗？如果备两周的货，还要补多少？」

1. Product 查到松绿色对应的 SKU。Inventory 查到实物库存 20 件。
2. Sales 返回最近 30 天已出库 150 件，日均 5 件。
3. Agent 回答「按最近 30 天的销量，现有 20 件约够卖 4 天。若要覆盖 14 天，预计需要 70 件，建议另补 50 件。」这一步不创建提案。

全店预警由 Go 计算。指定 SKU 的补货建议由模型根据库存和销量计算，最后再处理展示精度。估算假设近期销售速度延续，不含采购提前期、在途库存和安全库存。

- 统计期销量为 0 时，不计算可售天数，也不据此建议采购。若库存也为 0，仍如实报告已缺货。
- 未建账、工具失败、SKU 已停用分别说明。未建账不等于库存为 0，查询失败不等于没有销量。停用 SKU 不主动建议补货。
- 只展示需要关注的 SKU，按已缺货、预计可售天数从短到长排列。列出规格、库存、统计期销量、预计可售天数和建议补货量。第一版使用对话表格。

### 2.3 滞销商品分析

1. 调用 `get_inventory_alerts`，查看带有 `slow_mover` 标记的 SKU。默认筛选库存至少 1 件且统计期销量为 0 的规格。
2. 商家指定「库存至少 30 件，近 30 天只卖出 2 件以内」时，按指定统计期传入 `slow_min_qty=30`、`slow_max_sales=2`。
3. 列出统计期、商品、规格、当前库存和已出库件数。某个颜色没卖出不代表整款滞销。新品、曾经缺货或中途下架都可能影响销量，现有数据不足时不推断原因。
4. 建议优先核对销售状态或暂缓补货。商家希望进一步排查时，再查商品详情，针对确实缺失的资料提出优化建议。若要求修改，沿用商品审批流程。

## 3. Go API 与 MCP 工具

库存有 4 个 Go 接口和对应的 MCP 工具。模型可用 3 个只读工具和 1 个 StoreHelm 本地提案工具。写工具仅供审批执行器使用。HTTP 路径以 `/api/v1/inventory` 为前缀。

| HTTP | MCP 工具 | 参数 | 用途 |
|---|---|---|---|
| `GET /skus` | `get_sku_inventory` | 必填 `product_ids`，1 至 50 个正整数 | 查询已明确的 SKU，适合指定商品、畅销榜或提案复核 |
| `GET /balances` | `list_inventory` | 可选 `max_qty`、`cursor`、`page_size` | 从库存表筛选缺货、低库存或分页扫描全部已建账 SKU |
| `GET /alerts` | `get_inventory_alerts` | 必填 `start_date`、`end_date`，可选 `low_qty`、`risk_days`、`slow_min_qty`、`slow_max_sales`、`cursor`、`page_size` | 按命中预警的 SKU 分页 |
| `POST /adjustments` | `adjust_inventory` | `warehouse_id`、`product_id`、`quantity_delta`、`request_id`，可选 `expected_qty` | 批准后登记一次实际出入库 |

### 3.1 读接口

三个读接口都返回仓库和 SKU 信息。Go 读取启用仓库的实际 ID，无启用仓库或存在多个启用仓库时返回错误。库存预警只统计本仓销量，独立销售报表沿用全店口径。

按 ID 批量查询时，MCP 接收数组，HTTP 沿用 Sales 的重复参数形式。按首次出现的顺序去重，返回每个已知 SKU 的库存。示例中的 ID 和数量仅用于说明接口。

```http
GET /api/v1/inventory/skus?product_ids=62&product_ids=63
```

```json
{
  "warehouse_id": 3,
  "warehouse_name": "杭州模拟仓",
  "items": [
    {"product_id": 62, "family_id": 45, "name": "远山徒步背包 雾灰", "unit": "件", "is_enabled": 1, "on_hand_qty": 0},
    {"product_id": 63, "family_id": 45, "name": "远山徒步背包 松绿", "unit": "件", "is_enabled": 1, "on_hand_qty": 20}
  ],
  "missing_product_ids": []
}
```

- 目录中存在但没有库存行时，返回 `on_hand_qty: null`。目录中不存在的 ID 放入 `missing_product_ids`。未建账 SKU 暂不允许直接调整。
- `GET /balances?max_qty=5&page_size=20` 返回相同的仓库和条目字段，另含 `has_more`、`next_cursor`。省略 `max_qty` 时查询全部已建账记录，传 0 只查缺货，负数无效。必须保留省略与零的区别。
- 按仓库过滤后，以 `product_id` 升序做游标分页，默认 20 条，上限 50 条。取多一条判断 `has_more`，下一页游标取本页最后返回的 SKU ID。沿用 Product 的游标编码。商品目录缺失的库存行保留 ID 和数量，标明资料缺失，禁止创建提案。
- `GET /alerts` 按北京时间统计，包含起止日期。默认低库存上限为 5 件，预测窗口为 7 天，可指定 1 至 365 天。响应包含 `period`，每条记录包含 `units_sold`、`days_of_cover` 和 `alerts`。销量为零时可售天数为 `null`。预警标记为 `out_of_stock`、`low_stock`、`stockout_risk` 和 `slow_mover`。
- 库存分页和预警只覆盖已建账记录。按指定 SKU 查询时才能分辨未建账和零库存。

### 3.2 写接口

实际入库和出库都需要人工批准。审批执行器始终传入预览中的 `expected_qty`，包括原余额为 0 的情况。

仅接受有符号的库存增量。正数为 `stock_in`，负数为 `stock_out`，由 Go 推导动作。数量使用整数，拒绝增量为 0、余额为负、整数越界、仓库不匹配和不存在的 SKU。

```json
{
  "warehouse_id": 3,
  "product_id": 63,
  "quantity_delta": 50,
  "expected_qty": 20,
  "request_id": "a8225158-8fc0-4eb7-8906-146743100407"
}
```

成功返回 `request_id`、`warehouse_id`、`product_id`、`quantity_delta` 和 `applied: true`。同一请求再次到达且仓库、SKU、增量相同，返回原操作成功，不重复记账。同一编号用于不同操作时拒绝。当前余额需通过读接口查询，不能将重放时的余额当作原操作结果。

HTTP 400 表示参数错误，404 表示商品或库存记录不存在，409 表示余额变化、库存不足或请求冲突。MCP 将明确的业务拒绝转成 `applied: false` 和原因。网络中断、超时、服务端异常或响应无法核对时，执行结果标为 `unknown`，不自动重试。

## 4. 表结构和事务

沿用 [inventory.sql](../../commerce-go/migrations/inventory.sql)、[warehouse.sql](../../commerce-go/migrations/warehouse.sql) 和 [商品表](../../commerce-go/migrations/product.sql)。第一版不改表，不新增物理外键，也不把库存放回商品表。

| 表 | 字段与约束 | 职责 |
|---|---|---|
| `warehouses` | `id`、`name`、`status` | 确定当前启用仓库，不做仓库管理页面 |
| `inventories` | `warehouse_id`、`product_id` 联合唯一，`on_hand_qty >= 0`，`updated_at` | 保存每个 SKU 当前的实物余额 |
| `inventory_movements` | `request_id` 唯一，记录仓库、SKU、`action`、`quantity_delta`、`created_at` | 每次成功调整写一条流水。手工调整必须填请求编号，`sales_order_detail_id` 留空 |

库存只有实物量，尚未维护预占、锁定或在途数量。已有模拟销售订单不会自动扣减库存。后续联调使用独立准备的当前余额，不把过去 90 天的已出库订单再扣一次。

### 4.1 审批期间余额变化

提案展示「松绿色增加 50 件，20 → 70」。如果批准前余额已变成 12 件，Go 拒绝本次写入，商家需要按最新库存重新确认。

### 4.2 一次批准如何落库

`InventoryService` 通过 `repo.Transaction.InTx` 管理事务。余额和流水一起提交或回滚。

1. 先插入流水，利用 `request_id` 唯一索引识别重复请求。重复时回滚本次事务，读取已提交的流水并核对操作内容。
2. 新请求核对启用仓库和 SKU，再按仓库、SKU 和预期余额执行原子增减，保证余额非负且不越界。
3. 更新未命中时检查库存记录和当前余额，返回具体原因。任一步失败都回滚本次流水。

## 5. 代码职责与审批流程

### Go

沿用商品与销售模块的 `handler → service → repo` 分层。请求与响应结构放在 `internal/dto/inventory.go`。在 [生成入口](../../commerce-go/cmd/gen/generate.go) 注册库存余额、流水和仓库表并重新生成 Model 与 Query。

| 方法 | 职责 |
|---|---|
| `InventoryRepo.GetActiveWarehouse` | 读取当前启用仓库 |
| `ProductRepo.GetSKUsByIDs` | 一次查一批 SKU 的当前名称、所属商品、单位和启用状态 |
| `InventoryRepo.GetSKUInventory` | 按仓库和 SKU ID 批量读取余额 |
| `InventoryRepo.ListInventory` | 按仓库、件数上限和游标查询余额 |
| `InventoryRepo.GetMovementByRequestID` | 查询已完成的调整，用于识别重复请求 |
| `InventoryRepo.CreateMovement` | 插入变动流水 |
| `InventoryRepo.AdjustQuantity` | 按预期余额原子增减库存，失败时返回错误 |

各 Repo 只查本模块的表。Service 按页批量补齐 SKU 信息，不逐行查商品。销售数据继续由 [Sales](sales.md) 提供，不在 Go 库存接口里计算补货建议。

### MCP 与 StoreHelm

1. `mcp-server/tools/inventory.py` 声明四个工具，`go_client.py` 负责 HTTP 调用。沿用当前共享的 MCP 会话和 HTTP 连接池。
2. 在 `modules/inventory/__init__.py` 注册三个读工具、本地 `propose_inventory_adjustment` 和 `inventory_adjustment` 执行器。将模块加入 `bootstrap.MODULES`。模型拿不到 `adjust_inventory`。
3. 本地提案工具接收 `product_id`、`quantity_delta`、`note`，修订时附 `replaces_change_id`。只接受明确的入库或出库意图和数量。审批前每个 SKU 单独一张卡片。提案工具直接调用 `get_sku_inventory` 获取当前余额和目标资料，不信任模型提供的原值，不新增库存 State 字段。
4. 复用 PostgreSQL 的 `changes`。将仓库和 SKU 组合为 `target_id`，例如 `3:63`。名称显示仓库、商品和规格。前后值分别保存 `{"on_hand_qty":20}` 和 `{"on_hand_qty":70}`，`expected_version` 留空。拒绝未建账、停用、目标不明确或预计扣成负数的提案。
5. 审批卡片展示「入库 50 件，20 → 70」、仓库、规格和原因。修改仍生成新提案并作废原提案。拒绝不写 MySQL。批准后执行器从提案还原增量和预期余额，以 `change_id` 作为 `request_id` 执行写入，按现有 `applied / failed / unknown` 状态显示结果。前端反馈文案按提案类型区分商品资料与库存。

## 6. 实施后验收

| 场景 | 预期结果 |
|---|---|
| 同款三个颜色，仅松绿缺货 | 只报告松绿缺货，不把整款商品判为缺货 |
| 零库存、未建账、商品不存在 | 分别返回 0、null、缺失 ID，不能相互替代 |
| 不传件数、传 0、传 5 | 分别查全部已建账记录、仅缺货、库存不超过 5 的记录。翻页无遗漏或重复 |
| 库存 20，30 天销量 150 | 约够 4 天，备足 14 天建议补 50 件。咨询结束后没有待审批提案 |
| 库存 30，日销 10 | 进入未来 7 天风险名单，不能被低库存 5 件阈值漏掉 |
| 库存 5，近 30 天只售出 1 件 | 命中 5 件低库存预警，不命中未来 7 天缺货预警 |
| 库存 3，日销 1，同时查询两种预警 | 同一 SKU 只展示一次，标明低库存和预计 3 天售罄 |
| 同款商品中仅一种颜色有库存且近 30 天零成交 | 只列该规格为滞销候选，说明时间范围，不把整款商品判为滞销 |
| 商家分别询问单期销售额和综合经营简报 | 前者只查销售，后者按需补充库存和审批事项，不触发写入 |
| 零销量、销售工具异常、只查了一页 | 不除零、不编造补货量、不宣称全店检查完成 |
| 只说计划补货、规格不明确 | 不生成实际入库提案，追问必要信息 |
| 从零入库、恰好扣完、超量出库 | 前两种允许，超量拒绝。余额和流水始终一致 |
| 修订、拒绝、批准 | 原提案作废或被拒绝时无写入，只有批准的最终方案生效 |
| 两份独立提案分别增加 10 件和 20 件，初始库存 20 件 | 先批准增加 10 件后，余额为 30 件。第二份因原余额变化而失败 |
| 同一请求重复到达、事务回滚、写入响应丢失 | 只记一次，失败全回滚，结果未明时不自动重试 |
| 跨模块联调 | 用同一组 SKU 核对 Go、MCP、Agent 和审批卡片中的数量、单位、仓库与日期，确认销售历史不会重复扣库 |
