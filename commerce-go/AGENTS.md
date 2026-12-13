# commerce-go 开发约定

## 模块边界

- `internal/handler` 负责 HTTP 参数绑定、格式校验和响应映射。`internal/dto` 定义请求与响应结构，不直接将 GORM Model 作为 API 响应。
- `internal/service` 实现业务规则、跨 Repo 编排和事务边界。按用例注入所需的 Repo，跨模块读取批量按 ID 查询，在 Service 组装结果。
- `internal/repo` 定义接口，`internal/data` 实现数据访问，不导入 Service。每个 Repo 只访问本模块拥有的表，可在模块内联查和聚合。原生 SQL 同样遵守此边界。

## 事务

- 多步写入需要一起生效时，由 Service 注入 `repo.Transaction` 并调用 `InTx`。相关 Repo 和事务管理器共享同一个 `*data.Data`。
- 将回调的 `ctx` 传给所有参与事务的 Repo。统一通过 `r.data.Query(ctx)` 获取查询对象，用 `WithContext(ctx)` 执行 SQL。回调内串行操作，事务上下文不带出回调。
- 显式向外返回 Repo 错误。嵌套 `InTx` 复用外层事务，由最外层提交或回滚。嵌套回调返回错误或触发 panic 后，外层不能再提交。
- 跨模块读取确需一致快照时，让相关查询共享同一个只读事务快照。

## 生成、启动与验证

- 在 `commerce-go/` 执行 `docker compose up -d --wait mysql` 启动 MySQL，执行 `go run ./cmd/server -addr 127.0.0.1:8080` 启动 API。
- 表结构变更后，先确认开发库已应用对应 SQL，再检查 `cmd/gen/generate.go` 的表清单，执行 `go run ./cmd/gen`。检查 `internal/data/model` 和 `internal/data/query` 的差异，不手改生成文件。
- 用 `go build ./...` 检查编译，运行 `go test ./...` 并确认是否有实际测试。事务改动另行验证成功提交和失败回滚。
