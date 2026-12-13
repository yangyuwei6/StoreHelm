# StoreHelm 开发约定

## 代码放置

Python 源码位于 `src/storehelm/`。模块和函数用 `snake_case`，类用 `PascalCase`。

- `main.py` 管理 FastAPI 生命周期，`bootstrap.py` 组装应用依赖，`config.py` 读取配置。
- `agent/factory.py` 构建 Agent，`prompts.py` 维护系统提示词，`runtime.py` 运行对话并读取状态。
- `api/` 处理 HTTP 和 SSE。会话生命周期放在 `sessions/`，通用审批流程放在 `approvals/`。
- `persistence/` 管理 PostgreSQL 和 LangGraph 检查点。会话、提案等本地数据的 SQL 放在 `persistence/repositories/`，类名使用 `XxxRepository`。
- `integrations/mcp.py` 负责发现 MCP 工具和读取结构化结果。Agent 不直接访问电商业务数据库。

## 扩展业务能力

1. 在 `modules/<业务名>/` 按需添加参数模型、工具和提案逻辑。业务流程说明放在 `skills/<业务名>/SKILL.md`，由加载器发现。
2. 在模块的 `__init__.py` 中用 `build_module(store, mcp)` 依次返回模型可见工具列表、按提案类型索引的审批执行器和中间件列表。无需中间件时返回空列表。在 `bootstrap.MODULES` 注册模块。
3. 显式选择模型可用的工具。模型可以创建提案，电商写工具只传给审批执行器。用户批准后由程序执行，不能依赖提示词或 Skill 限制写入。
4. 需要在工具之间传递的运行状态统一定义在 `agent/state.py` 的 `StoreHelmState`。模块中间件维护自己的字段，明确数据何时失效以及并行更新如何合并。

## 启动与验证

- 在 `StoreHelm/` 配置好本地环境，执行 `docker compose up -d --wait postgres`。依赖服务就绪后执行 `uv run python -B -m storehelm.main`。
- 用 `uv run python -B -c "from storehelm.main import app"` 检查应用导入。此命令不会运行启动生命周期。
- 涉及审批时验证拒绝不写入、批准只执行一次，以及写入结果无法确认时不会自动重试。商品流程示例见 [docs/product.md](docs/product.md)。
