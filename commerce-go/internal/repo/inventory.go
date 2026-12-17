package repo

import (
	"context"

	"storehelm/internal/data/model"
)

// InventoryRepo 定义仓库、库存余额和库存流水的持久化操作。
type InventoryRepo interface {
	// 查询当前启用的仓库。
	GetActiveWarehouse(ctx context.Context) (*model.Warehouse, error)

	// 根据 SKU ID 批量查询指定仓库的库存余额。
	GetSKUInventory(ctx context.Context, warehouseID int64, ids []int64) ([]*model.Inventory, error)

	// 按 SKU ID 升序分页查询仓库库存，可按库存上限筛选。
	ListInventory(ctx context.Context, warehouseID, cursor int64, maxQty *int64, limit int) ([]*model.Inventory, bool, error)

	// 根据请求编号查询库存流水。
	GetMovementByRequestID(ctx context.Context, requestID string) (*model.InventoryMovement, error)

	// 创建一条库存变动流水。
	CreateMovement(ctx context.Context, movement *model.InventoryMovement) error

	// 增减指定仓库的 SKU 库存，可校验调整前的余额。
	AdjustQuantity(ctx context.Context, warehouseID, productID, delta int64, expectedQty *int64) error
}
