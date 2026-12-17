package repo

import (
	"context"

	"storehelm/internal/data/model"
)

// ProductSearchItem 是商品目录中的商品族摘要。
type ProductSearchItem struct {
	ID             int64
	Name           string
	Category       string
	ContentQuality *string
}

// ProductRepo 定义商品持久化操作，由 data 层实现。
type ProductRepo interface {
	// 批量读取已有 SKU，缺失的 ID 不返回。
	GetSKUsByIDs(ctx context.Context, ids []int64) ([]*model.Product, error)

	// 创建商品族并回填主键。
	CreateFamily(ctx context.Context, family *model.ProductFamily) error

	// 创建已关联商品族的 SKU 并返回数据库中的完整记录。
	CreateSKU(ctx context.Context, sku *model.Product) (*model.Product, error)

	// 根据 ID 查询 SKU
	GetSKUByID(ctx context.Context, id int64) (*model.Product, error)

	// 游标分页查询 SKU
	ListSKUs(ctx context.Context, cursor int64, limit int) ([]*model.Product, bool, error)

	// 按 ID 更新请求提供的 SKU 字段
	UpdateSKU(ctx context.Context, id int64, changes map[string]any) error

	// 搜索商品目录，按商品族 ID 分页。SKU 命中时返回所属商品族。
	ListProductFamilies(ctx context.Context, cursor int64, limit int, keyword, category, contentQuality string) ([]ProductSearchItem, bool, error)

	// 根据 ID 查询商品族的共享资料。
	GetFamilyByID(ctx context.Context, id int64) (*model.ProductFamily, error)

	// 按 ID 升序查询商品族旗下的 SKU。
	ListSKUsByFamilyID(ctx context.Context, familyID int64) ([]*model.Product, error)

	// 仅在商品族版本匹配时更新资料并递增版本。
	UpdateFamily(ctx context.Context, id, expectedVersion int64, changes map[string]any) error
}
