# commerce-go

StoreHelm 的 Go 后端服务，通过 HTTP 为 MCP Server 提供接口。

## 本地运行

需要 Go 1.25 或更高版本和 Docker Compose。首次搭建时在项目根目录执行以下命令。已有配置和数据卷可跳过此步。

```powershell
Copy-Item .env.example .env
docker volume create commerce_go_mysql_data
```

确认 `configs/config.yaml` 中的数据库连接信息与 `.env` 一致。MySQL 默认地址为 `127.0.0.1:3307`。

```powershell
docker compose up -d --wait mysql
go run ./cmd/server -addr 127.0.0.1:8080
```

## 开发命令

编译与静态检查

```powershell
go build ./...
go vet ./...
```

数据库表结构变更后，使用 GORM Gen 重新生成模型和查询代码。

```powershell
go run ./cmd/gen
```
