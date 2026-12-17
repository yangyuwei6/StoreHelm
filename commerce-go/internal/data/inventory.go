package data

import (
	"context"
	"errors"
	"fmt"
	"math"

	"gorm.io/gorm"
	"gorm.io/gorm/clause"

	"storehelm/internal/apierrors"
	"storehelm/internal/data/model"
	"storehelm/internal/repo"
)

type inventoryRepo struct {
	data *Data
}

func NewInventoryRepo(data *Data) repo.InventoryRepo {
	return &inventoryRepo{data: data}
}

func (r *inventoryRepo) GetActiveWarehouse(ctx context.Context) (*model.Warehouse, error) {
	w := r.data.Query(ctx).Warehouse
	rows, err := w.WithContext(ctx).Where(w.Status.Eq(1)).Limit(2).Find()
	if err != nil {
		return nil, err
	}
	if len(rows) == 0 {
		return nil, apierrors.ErrNoActiveWarehouse
	}
	if len(rows) > 1 {
		return nil, apierrors.ErrMultipleActiveWarehouses
	}
	return rows[0], nil
}

func (r *inventoryRepo) GetSKUInventory(ctx context.Context, warehouseID int64, ids []int64) ([]*model.Inventory, error) {
	i := r.data.Query(ctx).Inventory
	return i.WithContext(ctx).Where(i.WarehouseID.Eq(warehouseID), i.ProductID.In(ids...)).Find()
}

func (r *inventoryRepo) ListInventory(ctx context.Context, warehouseID, cursor int64, maxQty *int64, limit int) ([]*model.Inventory, bool, error) {
	i := r.data.Query(ctx).Inventory
	rows := i.WithContext(ctx).Where(i.WarehouseID.Eq(warehouseID), i.ProductID.Gt(cursor))
	if maxQty != nil {
		rows = rows.Where(i.OnHandQty.Lte(*maxQty))
	}
	items, err := rows.Order(i.ProductID.Asc()).Limit(limit + 1).Find()
	if err != nil {
		return nil, false, err
	}
	hasMore := len(items) > limit
	if hasMore {
		items = items[:limit]
	}
	return items, hasMore, nil
}

func (r *inventoryRepo) GetMovementByRequestID(ctx context.Context, requestID string) (*model.InventoryMovement, error) {
	m := r.data.Query(ctx).InventoryMovement
	row, err := m.WithContext(ctx).Where(m.RequestID.Eq(requestID)).First()
	if errors.Is(err, gorm.ErrRecordNotFound) {
		return nil, nil
	}
	return row, err
}

func (r *inventoryRepo) CreateMovement(ctx context.Context, movement *model.InventoryMovement) error {
	err := r.data.Query(ctx).InventoryMovement.WithContext(ctx).Create(movement)
	if errors.Is(err, gorm.ErrDuplicatedKey) {
		return apierrors.ErrDuplicateMovement
	}
	return err
}

func (r *inventoryRepo) AdjustQuantity(ctx context.Context, warehouseID, productID, delta int64, expectedQty *int64) error {
	i := r.data.Query(ctx).Inventory
	warehouse := i.WarehouseID.Eq(warehouseID)
	product := i.ProductID.Eq(productID)
	update := i.WithContext(ctx).Where(warehouse, product)
	if expectedQty != nil {
		update = update.Where(i.OnHandQty.Eq(*expectedQty))
	}
	// 在加法前判断边界，避免 MySQL 先计算出越界结果。
	if delta > 0 {
		update = update.Where(i.OnHandQty.Lte(math.MaxInt64 - delta))
	} else {
		update = update.Where(i.OnHandQty.Add(delta).Gte(0))
	}
	result, err := update.UpdateSimple(i.OnHandQty.Add(delta))
	if err != nil {
		return err
	}
	if result.RowsAffected == 1 {
		return nil
	}

	// 仅未命中时读取当前余额，避免用事务开始时的旧快照判断失败原因。
	row, err := i.WithContext(ctx).Where(warehouse, product).
		Clauses(clause.Locking{Strength: "SHARE"}).First()
	if errors.Is(err, gorm.ErrRecordNotFound) {
		return apierrors.ErrInventoryNotFound
	}
	if err != nil {
		return err
	}
	if expectedQty != nil && row.OnHandQty != *expectedQty {
		return fmt.Errorf("%w: balance changed", apierrors.ErrInventoryConflict)
	}
	if delta < 0 {
		return fmt.Errorf("%w: insufficient stock", apierrors.ErrInventoryConflict)
	}
	return fmt.Errorf("%w: quantity overflow", apierrors.ErrInvalidInventoryInput)
}
