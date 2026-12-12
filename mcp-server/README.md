# mcp-server

StoreHelm 使用的 MCP 工具服务，通过 HTTP 调用 `commerce-go`，提供商品搜索、详情查询和资料更新工具。

在本目录安装依赖并启动服务。

```powershell
uv sync --locked
uv run python server.py
```

Go API 默认地址是 `http://127.0.0.1:8080`，可在启动前设置 `GO_API_URL`。MCP 地址是 `http://127.0.0.1:8081/mcp`，StoreHelm 通过 `MCP_URL` 连接。

## 商品工具与 Go API

| 工具 | Go 请求 |
| --- | --- |
| `search_products` | `GET /api/v1/products` |
| `get_product_detail` | `GET /api/v1/products/:id` |
| `update_product_content` | `PATCH /api/v1/products/:id` |

三个工具使用商品族 ID。详情中的 `variants[].id` 是 SKU ID。
