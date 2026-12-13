# mcp-server 开发约定

## 工具与客户端

- `server.py` 负责 FastMCP 初始化、生命周期和工具注册。通过 `GO_API_URL` 配置上游地址，复用生命周期创建的 `GoBackendClient`。
- 在 `tools/<业务名>.py` 定义工具和 `register_<业务名>_tools(mcp)`，在 `server.py` 调用注册函数。只读工具标记 `readOnlyHint=True`，该标记不能代替权限控制。
- 用类型注解、Pydantic 和简短的工具描述说明参数、用途及返回值。返回可供调用方直接读取的结构化数据。
- `go_client.py` 统一处理 HTTP 路径、请求参数、响应解析和错误映射。区分业务冲突与网络或服务异常，不能把未确认的写入报告为成功。
- 需要原子完成的写入由一个 Go API 完成，不在工具中串联多次写入模拟事务。

## 启动与验证

- 在 `mcp-server/` 执行 `uv run python -B server.py` 启动服务。默认 MCP 地址为 `http://127.0.0.1:8081/mcp`。
- 用 `uv run python -B -c "import asyncio, server; print([t.name for t in asyncio.run(server.mcp.list_tools())])"` 检查工具注册。此命令不调用 Go API。
- 工具变更后验证输入约束、实际 HTTP 请求和结构化返回值，并核对 StoreHelm 使用的工具名称和字段。
