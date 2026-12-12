# 一次商品改名如何执行

假设用户说「把 7 号商品从 A 改成 B」。Agent 先创建提案，用户批准后才执行写入。用户追问结果时，Agent 可以通过 `get_change_status` 查询执行状态。

下文路径相对 [src/storehelm](../src/storehelm)。

## 第一步，决定模型能做什么

[main.py](../src/storehelm/main.py) 在 FastAPI 生命周期中打开连接池、准备数据库和检查点、加载 MCP 工具。接着看 [bootstrap.py](../src/storehelm/bootstrap.py) 的两个返回值。

- `agent_tools` 交给 `agent/factory.py`。工厂再加入加载 Skill 的工具，创建 LangChain Agent。
- `approvals` 交给审批路由。商品写工具只通过审批执行器使用。连接 MCP 后发现的工具需要显式选择才能交给模型。

工具工厂用闭包保存服务对象。服务在启动时创建，可供多个请求使用。会话 ID 和工具调用 ID 则在每次调用时从 ToolRuntime 读取。不要把当前商家、当前商品或当前请求的消息存在共享服务属性里。

## 第二步，从聊天到待审批卡片

1. `api/routes/chat.py` 获取会话锁并返回 SSE。锁的 PostgreSQL 实现位于 `persistence/session_lock.py`。
2. `agent/runtime.py` 把会话 ID 作为 LangGraph 的 thread_id 传入。模型根据提示词和 `skills/product/SKILL.md` 选择工具。Skill 可以描述如何挑选候选商品，不能保证模型一定遵循流程。
3. [商品工具](../src/storehelm/modules/product/tools.py) 从成功的详情工具消息中提取商品 7 的最近快照。用户输入的「A」不能代替工具证据。Pydantic 在 `schemas.py` 检查字段和值。
4. [提案服务](../src/storehelm/modules/product/proposals.py) 校验商品和字段，用会话 ID 与调用 ID 生成稳定的提案 ID。提案保存详情返回的 version 作为 expected_version。变更内容只保存本次涉及的字段，旧值是 `{"name":"A"}`，新值是 `{"name":"B"}`。
5. `persistence/repositories/changes.py` 保存提案。替换操作在同一事务内检查原提案是否仍待审批。SSE 的 done 和重新打开会话都通过 `sessions.py` 组装消息与卡片。

## 第三步，用户点击批准

这是一次独立的 HTTP 请求，无需再次运行模型。

1. `api/routes/changes.py` 把决定交给 [ApprovalService](../src/storehelm/changes/service.py)。数据库只允许 pending 进入 applying 或 rejected。审批服务按 kind 找到商品执行函数。
2. `ProductProposalService.apply` 将提案保存的版本和变更一起交给 MCP。Go 在同一条 SQL 中检查版本、更新所有字段并递增版本。即使另一个提案只修改了类目，旧版本的改名提案也会进入 conflict。旧提案缺少版本时需要重新提议。写入结果无法确认时返回 unknown，不能直接重试。
3. `integrations/mcp/product.py` 负责把商品操作转换为 MCP 调用。Go 服务负责业务校验和实际更新。
4. 审批结果存入 changes 表。聊天检查点可能仍然只有「等待审批」。下一轮模型可使用 `changes/tools.py` 中的只读工具按会话和提案 ID 查最新状态。

## 练习，增加一种库存提案

先写一个测试，描述 SKU 库存不足时应如何处理。然后增加 `modules/inventory/` 的输入模型、工具和提案服务，给它一个库存接口。在 `integrations/mcp/` 实现接口，在 `bootstrap.py` 注册模型工具和审批执行器。最后编写 Skill，说明如何定位 SKU 和向用户解释调整。只有商品与库存都需要的规则才考虑提取到公共代码。

## 当前边界

本地单用户模式。所有商品资料写入都要递增版本。进程退出仍可能让提案停在 applying，版本校验无法确认上一次请求是否成功。
