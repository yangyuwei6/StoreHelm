package data

import (
	"context"

	"gorm.io/gen/field"

	"storehelm/internal/data/query"
	"storehelm/internal/repo"
)

const salesAmounts = `
 COALESCE(SUM(d.quantity * d.unit_price), 0.00) AS revenue,
 COALESCE(SUM(d.quantity), 0) AS units_sold`

const salesTotals = salesAmounts + ", COUNT(DISTINCT o.id) AS orders"

type salesRepo struct {
	data *Data
}

func NewSalesRepo(data *Data) repo.SalesRepo {
	return &salesRepo{data: data}
}

func (r *salesRepo) shippedOrders(ctx context.Context, filter repo.SalesFilter) query.ISalesOrderDo {
	q := r.data.Query(ctx)
	order := q.SalesOrder.As("o")
	detail := q.SalesOrderDetail.As("d")
	orders := order.WithContext(ctx).
		Join(detail, detail.OrderID.EqCol(order.ID)).
		Where(
			order.Status.Eq("shipped"),
			order.ShippedAt.Gte(filter.Start),
			order.ShippedAt.Lt(filter.End),
		)
	if filter.WarehouseID != 0 {
		orders = orders.Where(order.WarehouseID.Eq(filter.WarehouseID))
	}
	return orders
}

func (r *salesRepo) GetOverview(ctx context.Context, filter repo.SalesFilter) (*repo.SalesSummary, error) {
	var summary repo.SalesSummary
	err := r.shippedOrders(ctx, filter).
		Select(field.NewUnsafeFieldRaw(salesTotals)).
		Scan(&summary)
	if err != nil {
		return nil, err
	}
	return &summary, nil
}

func (r *salesRepo) GetTrend(ctx context.Context, filter repo.SalesFilter, familyID, productID *int64) ([]repo.SalesTrendItem, error) {
	orders := r.shippedOrders(ctx, filter)
	detail := r.data.Query(ctx).SalesOrderDetail.As("d")
	if familyID != nil {
		orders = orders.Where(detail.FamilyID.Eq(*familyID))
	}
	if productID != nil {
		orders = orders.Where(detail.ProductID.Eq(*productID))
	}
	var items []repo.SalesTrendItem
	err := orders.
		Select(
			field.NewUnsafeFieldRaw("DATE_FORMAT(o.shipped_at, '%Y-%m-%d') AS date"),
			field.NewUnsafeFieldRaw(salesTotals),
		).
		Group(field.NewField("", "date")).
		Scan(&items)
	return items, err
}

func (r *salesRepo) ListProductSales(ctx context.Context, filter repo.SalesFilter, sortBy string, limit int) ([]repo.ProductSalesItem, bool, error) {
	familyID := r.data.Query(ctx).SalesOrderDetail.As("d").FamilyID
	sortField := field.NewField("", "revenue")
	if sortBy == "units_sold" {
		sortField = field.NewField("", "units_sold")
	}
	// 同一商品改名后仍按商品族汇总，展示任一成交名称。
	var items []repo.ProductSalesItem
	err := r.shippedOrders(ctx, filter).
		Select(
			familyID,
			field.NewUnsafeFieldRaw("ANY_VALUE(d.product_name) AS name"),
			field.NewUnsafeFieldRaw(salesAmounts),
		).
		Group(familyID).
		Order(sortField.Desc(), familyID.Asc()).
		Limit(limit + 1).
		Scan(&items)
	if err != nil {
		return nil, false, err
	}
	if len(items) > limit {
		return items[:limit], true, nil
	}
	return items, false, nil
}

func (r *salesRepo) GetSKUSales(ctx context.Context, filter repo.SalesFilter, productIDs []int64) ([]repo.SKUSalesItem, error) {
	productID := r.data.Query(ctx).SalesOrderDetail.As("d").ProductID
	var items []repo.SKUSalesItem
	err := r.shippedOrders(ctx, filter).
		Where(productID.In(productIDs...)).
		Select(productID, field.NewUnsafeFieldRaw(salesAmounts)).
		Group(productID).
		Scan(&items)
	return items, err
}
