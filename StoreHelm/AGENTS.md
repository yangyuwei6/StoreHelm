# StoreHelm 开发约定

每次修改 Python 代码并完成验证后，清理本次在项目源码目录中生成的 `__pycache__`。

Go 电商业务服务位于 `../commerce-go/`，Go 的模块边界、事务和商品查询约定见该项目的 `AGENTS.md`。

## MCP 工具和 Skill

- Python MCP 服务位于同级目录 `../mcp-server/`，工具通过 `GO_API_URL` 调用 `commerce-go` 的 HTTP API。Python Agent 通过 Streamable HTTP 连接 MCP 服务，客户端位于 `src/storehelm/integrations/mcp/client.py`。
- 参考 Anthropic `merchant-agent` 的工作流和业务目标。工具的边界按 StoreHelm 的业务能力设计，一个参考工具的功能可以由多个工具完成。
- Skill 根据任务选择工具和调用顺序。需要一次完成的业务写入封装成一个 Go UseCase，再通过一个工具调用。Go 服务负责商品业务校验和写入事务。StoreHelm 保存修改提案、检查审批状态，并在批准后通过 MCP 传递提案保存的商品版本，由 Go 原子校验版本并写入。
