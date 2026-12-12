package data

import (
	"context"
	"errors"

	"storehelm/internal/data/query"
	"storehelm/internal/repo"
)

var _ repo.Transaction = (*Data)(nil)

// 按 Data 实例隔离事务，防止不同数据库误用同一个 Query。
type transactionKey struct{ owner *Data }

type transaction struct {
	query       *query.Query
	rollbackErr error
}

func (d *Data) transaction(ctx context.Context) *transaction {
	tx, _ := ctx.Value(transactionKey{d}).(*transaction)
	return tx
}

// Query 是 Repo 获取查询对象的统一入口。普通请求使用默认连接池。
func (d *Data) Query(ctx context.Context) *query.Query {
	if tx := d.transaction(ctx); tx != nil {
		return tx.query
	}
	return d.baseQuery
}

// InTx 只在最外层开启事务。回调内串行使用 ctx，不得将它带出事务。
func (d *Data) InTx(ctx context.Context, fn func(context.Context) error) error {
	if tx := d.transaction(ctx); tx != nil {
		return tx.runNested(ctx, fn)
	}
	return query.Use(d.db.WithContext(ctx)).Transaction(func(q *query.Query) error {
		tx := &transaction{query: q}
		if err := fn(context.WithValue(ctx, transactionKey{d}, tx)); err != nil {
			return err
		}
		return tx.rollbackErr
	})
}

// 记录首次失败，即使外层忽略错误或捕获 panic，也不能提交部分写入。
func (tx *transaction) runNested(ctx context.Context, fn func(context.Context) error) error {
	if tx.rollbackErr != nil {
		return tx.rollbackErr
	}
	defer func() {
		if p := recover(); p != nil {
			if tx.rollbackErr == nil {
				tx.rollbackErr = errors.New("nested transaction panicked")
			}
			panic(p)
		}
	}()
	if err := fn(ctx); err != nil && tx.rollbackErr == nil {
		tx.rollbackErr = err
	}
	return tx.rollbackErr
}
