# 一次商品改名如何执行

假设用户说「把 7 号商品从 A 改成 B」。Agent 先创建提案，用户批准后才执行写入。用户追问结果时，Agent 可以通过 `get_change_status` 查询执行状态。

下文路径相对 [src/storehelm](../src/storehelm)。

## 第一步，决定模型能做什么

[main.py](../src/storehelm/main.py) 在 FastAPI 生命周期中打开连接池，委托 `bootstrap.build_services` 准备数据库、检查点和 MCP 工具。[bootstrap.py](../src/storehelm/bootstrap.py) 中的 `build_capabilities` 汇总各模块的工具、审批执行器和中间件。

- `agent_tools` 交给 `agent/factory.py`。工厂再加入加载 Skill 的工具，创建 LangChain Agent。
- `approvals` 交给审批路由。商品写工具只通过审批执行器使用。连接 MCP 后发现的工具需要显式选择才能交给模型。
- `middleware` 交给 Agent 工厂。各模块共用 [StoreHelmState](../src/storehelm/agent/state.py)，商品中间件负责维护当前会话读取过的商品版本。

工具工厂用闭包保存服务对象。服务在启动时创建，可供多个请求使用。会话 ID 和工具调用 ID 则在每次调用时从 ToolRuntime 读取。不要把当前商家、当前商品或当前请求的消息存在共享服务属性里。

## 第二步，从聊天到待审批卡片

1. `api/chat.py` 通过 `sessions/service.py` 预留会话并返回 SSE。`persistence/repositories/sessions.py` 中的 `SessionRepository.lock` 使用 PostgreSQL 锁防止同一会话并发执行。
2. `agent/runtime.py` 把会话 ID 作为 LangGraph 的 thread_id 传入。模型根据提示词和 `skills/product/SKILL.md` 选择工具。Skill 可以描述如何挑选候选商品，不能保证模型一定遵循流程。
3. [商品中间件](../src/storehelm/modules/product/middleware.py) 将成功查询且 ID 匹配的商品版本号写入 `product_versions`，同一会话跨轮保留最近读取的 200 件商品。重查前撤销对应商品的旧版本记录，查询失败或同批版本不一致时需要重新读取。
4. [提案工具](../src/storehelm/modules/product/tools.py) 取出商品 7 的版本号。[提案服务](../src/storehelm/modules/product/proposals.py) 在创建或修订前直接调用 MCP 核对商品 ID 和版本，查询结果不追加到模型消息。核对失败则清除该版本记录，保留原提案。核对通过后用本次查询的详情生成审批预览，用会话 ID 与调用 ID 生成提案 ID，保存已核对的版本号作为 expected_version。只保存实际发生变化的字段，全部相同时不创建提案。本例中，旧值是 `{"name":"A"}`，新值是 `{"name":"B"}`。
5. `persistence/repositories/changes.py` 保存提案。同一会话和调用 ID 重复保存相同内容时返回已有提案的当前状态，内容冲突时拒绝保存。替换操作在同一事务内检查原提案是否仍待审批。SSE 的 done 和重新打开会话都通过 `sessions/service.py` 组装消息与卡片。

## 第三步，用户点击批准

这是一次独立的 HTTP 请求，无需再次运行模型。

1. `api/changes.py` 把决定交给 [ApprovalService](../src/storehelm/approvals/service.py)。批准时，只有 pending 能进入 applying，审批服务按 kind 找到商品执行函数。拒绝或替换时，原提案进入 discarded，result 记录作废原因。
2. `ProductProposalService.apply` 通过 `integrations/mcp.py` 的 `call_tool` 调用 `update_product_content`，传入商品 ID、变更字段和提案保存的版本。旧提案缺少版本时需要重新提议。
3. Go 在同一条 SQL 中检查版本、更新所有变更字段并递增版本。即使另一个提案只修改了类目，旧版本的改名提案也会进入 failed，result 记录失败原因。提案服务检查返回的商品 ID 和 `updated`，无法确认写入结果时返回 unknown，不能直接重试。
4. 审批结果存入 changes 表。聊天检查点可能仍然只有「等待审批」。下一轮模型可使用 `approvals/tools.py` 中的只读工具按会话和提案 ID 查最新状态。

## 商品属性如何修改

提案工具和 Go PATCH 接口都接受属性补丁。例如 `{"attributes":{"材质":"纯棉","产地":null}}` 修改材质、删除产地并保留其他键。对象递归合并，数组整体替换。空的 `attributes` 对象会被忽略，只传空对象时请求无效。

提案保存修改前后的完整属性，审批卡片只列出发生变化的顶层键。批准时根据两份快照计算补丁，Go 在版本校验通过后用 `JSON_MERGE_PATCH` 写入。旧提案也按原预览计算删除项。若旧提案要求新增值为 JSON null 的属性，补丁无法表达该操作，执行会失败并保留原数据。

## 练习，增加一种库存提案

先写一个测试，描述 SKU 库存不足时应如何处理。然后增加 `modules/inventory/` 的输入模型、工具和提案服务。在 `__init__.py` 的 `build_module` 中把 MCP 写工具传给提案服务，分别返回模型可用的工具和审批执行器。将模块加入 `bootstrap.MODULES`，再编写 Skill，说明如何定位 SKU 和向用户解释调整。只有商品与库存都需要的规则才考虑提取到公共代码。

## 当前边界

本地单用户模式。所有商品资料写入都要递增版本。进程退出仍可能让提案停在 applying，版本校验无法确认上一次请求是否成功。
