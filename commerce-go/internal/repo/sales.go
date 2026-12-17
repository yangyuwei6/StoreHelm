package repo

import (
	"context"
	"time"

	"github.com/shopspring/decimal"
)

// SalesFilter 按出库时间统计，包含 Start，不包含 End。
type SalesFilter struct {
	WarehouseID int64 // 库存预警只统计本仓出库，零值沿用全店口径。
	Start       time.Time
	End         time.Time
}

type SalesSummary struct {
	Revenue   decimal.Decimal
	Orders    int64
	UnitsSold int64
}

type SalesTrendItem struct {
	Date string
	SalesSummary
}

type ProductSalesItem struct {
	FamilyID  int64
	Name      string
	Revenue   decimal.Decimal
	UnitsSold int64
}

type SKUSalesItem struct {
	ProductID int64
	Revenue   decimal.Decimal
	UnitsSold int64
}

// SalesRepo 统计已出库订单的销售数据。
type SalesRepo interface {
	// 汇总指定周期内的全店销售数据。
	GetOverview(ctx context.Context, filter SalesFilter) (*SalesSummary, error)

	// 按日聚合，只返回有出库记录的日期。
	GetTrend(ctx context.Context, filter SalesFilter, familyID, productID *int64) ([]SalesTrendItem, error)

	// 按商品族汇总，按销售额或件数降序排列。第二个返回值表示是否还有更多商品。
	ListProductSales(ctx context.Context, filter SalesFilter, sortBy string, limit int) ([]ProductSalesItem, bool, error)

	// 批量统计指定 SKU，只返回有出库记录的 SKU。
	GetSKUSales(ctx context.Context, filter SalesFilter, productIDs []int64) ([]SKUSalesItem, error)
}
