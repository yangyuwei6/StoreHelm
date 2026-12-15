# StoreHelm

电商运营助手。浏览器连接 StoreHelm，Agent 通过 MCP 调用 Go 电商服务。

## 本地启动

先启动 Docker Desktop。首次运行请先完成下方的[首次配置](#首次配置)。

在仓库根目录 `commerce` 打开三个 PowerShell 终端。按顺序执行，每个服务就绪后再启动下一个，保持三个终端运行。

**终端 1 · MySQL 和 Go API**

```powershell
Set-Location .\commerce-go
docker compose up -d --wait mysql
go run ./cmd/server -addr 127.0.0.1:8080
```

**终端 2 · MCP 服务**

```powershell
Set-Location .\mcp-server
uv run --locked python -B server.py
```

**终端 3 · PostgreSQL、Agent 和前端**

```powershell
Set-Location .\StoreHelm
docker compose up -d --wait postgres
uv run --locked python -B -m storehelm.main
```

看到 `Application startup complete` 后，打开 [http://127.0.0.1:8000/](http://127.0.0.1:8000/)。前端由 StoreHelm 提供，无需单独启动。

结束时按终端 3、2、1 的顺序分别按 `Ctrl+C`。数据库容器会继续运行。如需暂停数据库，在终端 3 和终端 1 分别执行 `docker compose stop`。

## 首次配置

准备 Go 1.25+、Python 3.12+、uv 和 Docker Compose。在仓库根目录执行以下命令，已有配置会保留。

```powershell
if (!(Test-Path .\commerce-go\.env)) {
    Copy-Item .\commerce-go\.env.example .\commerce-go\.env
}
if (!(Test-Path .\commerce-go\configs\config.yaml)) {
    Copy-Item .\commerce-go\configs\config.example.yaml .\commerce-go\configs\config.yaml
}
if (!(Test-Path .\StoreHelm\.env)) {
    Copy-Item .\StoreHelm\.env.example .\StoreHelm\.env
}
docker volume create commerce_go_mysql_data
uv sync --directory .\mcp-server --locked
uv sync --directory .\StoreHelm --locked
```

- 在 `commerce-go/.env` 设置 MySQL 账号和密码，将数据库名、账号、密码同步到 `commerce-go/configs/config.yaml`。默认端口为 `3307`。若修改 `MYSQL_VOLUME_NAME`，创建数据卷时使用相同名称。
- 在 `StoreHelm/.env` 填写 `deepseek_API_key`，确认 `POSTGRES_DSN` 中的密码与 `AGENT_POSTGRES_PASSWORD` 一致。默认端口为 `5433`。
- 新库会自动建表，初始不包含演示商品和订单。
