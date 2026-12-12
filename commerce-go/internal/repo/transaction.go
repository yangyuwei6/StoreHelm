package repo

import "context"

// Transaction 管理一个用例的事务边界。回调内必须使用收到的 ctx。
// 同一事务中嵌套调用共享提交结果，任一层失败都会回滚。
type Transaction interface {
	InTx(ctx context.Context, fn func(context.Context) error) error
}
