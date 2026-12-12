# StoreHelm

## 启动商品助手

在项目根目录启动 Agent 的 PostgreSQL。首次配置时，将 `.env.example` 复制为 `.env` 并填写模型的 API Key。已有 `.env` 直接沿用。

```powershell
docker compose up -d --wait postgres
uv sync --locked
```

Go API 和 MCP 服务启动后，在 StoreHelm 根目录运行 `uv run python -m storehelm.main`，然后打开 [商品助手](http://127.0.0.1:8000/) 开始对话。

第一次读项目，建议先看 [一次商品改名如何执行](docs/product.md)，再运行离线测试。Python 源码在 `src/storehelm/`。

```powershell
uv run python -B -m unittest discover -s tests -v
```

## 电商服务和 MCP

本地 Go 电商服务放在与 StoreHelm 同级的 `commerce-go/`，它自己的 Compose 启动 MySQL。 [commerce-go 启动说明](../commerce-go/README.md)

MCP 服务也放在 StoreHelm 的同级目录 `mcp-server/`。Go 服务启动后，在 `mcp-server/` 运行 `uv run python server.py`。通过 `GO_API_URL` 指定 Go 服务地址，默认是 `http://127.0.0.1:8080`。Python Agent 通过 `MCP_URL` 访问 MCP Server，默认是 `http://127.0.0.1:8081/mcp`。 [MCP 启动说明](../mcp-server/README.md)

## 会话和聊天

发送 `POST /api/v1/chat`，请求体为 `{"message":"查看商品资料"}`。首次提问自动创建会话，SSE 首个 `session` 事件返回 `session_id`。后续提问在请求体中带上同一个 ID。`token` 事件提供文本增量，`done` 返回可见消息和提案卡片。

商品工具在 `modules/product/tools.py`，提案服务在 `modules/product/proposals.py`。提案保存在 PostgreSQL 的 `changes` 表，模型可通过 `get_change_status` 查询本会话内的执行结果。前端用 `POST /api/v1/changes/{change_id}/decision` 提交 `{"decision":"approve"}` 或 `{"decision":"reject"}`。审批服务按提案的 `kind` 调用对应的执行函数。批准商品提案时，商品服务复查待改字段后通过 MCP 写入。提案等待期间可继续聊天。

侧栏通过 `GET /api/v1/sessions` 读取会话列表，打开会话时通过 `GET /api/v1/sessions/{session_id}` 恢复消息和待审批项。会话和 LangGraph 检查点存于 PostgreSQL。当前本地单用户模式展示此实例的会话。
