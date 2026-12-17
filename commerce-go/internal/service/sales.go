package service

import (
	"context"
	"fmt"
	"time"

	"github.com/shopspring/decimal"

	"storehelm/internal/apierrors"
	"storehelm/internal/dto"
	"storehelm/internal/repo"
)

const maxSalesTrendDays = 90

type SalesService struct {
	sales repo.SalesRepo
}

// NewSalesService 创建销售服务，按已出库订单统计销售数据。
func NewSalesService(sales repo.SalesRepo) *SalesService {
	return &SalesService{sales: sales}
}

// salesFilter 生成销售查询条件和响应日期范围，查询时将结束日的次日零点作为截止时间。
func salesFilter(req dto.SalesPeriodRequest) (repo.SalesFilter, dto.SalesPeriodResponse) {
	return repo.SalesFilter{
			Start: req.StartDate,
			End:   req.EndDate.AddDate(0, 0, 1),
		}, dto.SalesPeriodResponse{
			StartDate: req.StartDate.Format(time.DateOnly),
			EndDate:   req.EndDate.Format(time.DateOnly),
		}
}

// GetOverview 汇总指定期间的全店销售额、订单数、销量和平均订单金额。
func (s *SalesService) GetOverview(ctx context.Context, req dto.SalesPeriodRequest) (*dto.GetSalesOverviewResponse, error) {
	filter, periodResp := salesFilter(req)

	row, err := s.sales.GetOverview(ctx, filter)
	if err != nil {
		return nil, err
	}

	result := &dto.GetSalesOverviewResponse{
		Period:    periodResp,
		Revenue:   row.Revenue.StringFixed(2),
		Orders:    row.Orders,
		UnitsSold: row.UnitsSold,
	}

	if row.Orders > 0 {
		average := row.Revenue.DivRound(decimal.NewFromInt(row.Orders), 2).StringFixed(2)
		result.AverageOrderValue = &average
	}

	return result, nil
}

// GetTrend 按天统计全店、商品族或单个 SKU 的销售趋势，没有出库记录的日期补零。
func (s *SalesService) GetTrend(ctx context.Context, req dto.GetSalesTrendRequest) (*dto.GetSalesTrendResponse, error) {
	filter, periodResp := salesFilter(req.SalesPeriodRequest)
	if filter.End.After(filter.Start.AddDate(0, 0, maxSalesTrendDays)) {
		return nil, fmt.Errorf("%w: trend period cannot exceed %d days", apierrors.ErrInvalidSalesInput, maxSalesTrendDays)
	}

	rows, err := s.sales.GetTrend(ctx, filter, req.FamilyID, req.ProductID)
	if err != nil {
		return nil, err
	}

	salesByDate := make(map[string]repo.SalesTrendItem, len(rows))
	for _, row := range rows {
		salesByDate[row.Date] = row
	}

	result := &dto.GetSalesTrendResponse{Period: periodResp}
	for day := filter.Start; day.Before(filter.End); day = day.AddDate(0, 0, 1) {
		date := day.Format(time.DateOnly)
		row := salesByDate[date]
		result.Items = append(result.Items, dto.SalesTrendItem{
			Date:      date,
			Revenue:   row.Revenue.StringFixed(2),
			Orders:    row.Orders,
			UnitsSold: row.UnitsSold,
		})
	}

	return result, nil
}

// ListProductSales 按商品族汇总销售数据，返回按销售额或销量降序排列的商品榜单。
func (s *SalesService) ListProductSales(ctx context.Context, req dto.ListProductSalesRequest) (*dto.ListProductSalesResponse, error) {
	filter, periodResp := salesFilter(req.SalesPeriodRequest)

	rows, hasMore, err := s.sales.ListProductSales(ctx, filter, req.SortBy, req.Limit)
	if err != nil {
		return nil, err
	}

	items := make([]dto.ProductSalesItem, len(rows))
	for i, row := range rows {
		items[i] = dto.ProductSalesItem{
			FamilyID:  row.FamilyID,
			Name:      row.Name,
			Revenue:   row.Revenue.StringFixed(2),
			UnitsSold: row.UnitsSold,
		}
	}

	return &dto.ListProductSalesResponse{
		Period:  periodResp,
		Items:   items,
		HasMore: hasMore,
	}, nil
}

// GetSKUSales 批量统计指定 SKU 的销售额和销量，按请求顺序去重返回。
func (s *SalesService) GetSKUSales(ctx context.Context, req dto.GetSKUSalesRequest) (*dto.GetSKUSalesResponse, error) {
	filter, periodResp := salesFilter(req.SalesPeriodRequest)

	rows, err := s.sales.GetSKUSales(ctx, filter, req.ProductIDs)
	if err != nil {
		return nil, err
	}

	// 按请求顺序为每个 SKU 预留一行，没有出库记录的保留零值。
	items := make([]dto.SKUSalesItem, 0, len(req.ProductIDs))
	indexBySKU := make(map[int64]int, len(req.ProductIDs))
	for _, id := range req.ProductIDs {
		if _, exists := indexBySKU[id]; exists {
			continue
		}
		indexBySKU[id] = len(items)
		items = append(items, dto.SKUSalesItem{
			ProductID: id,
			Revenue:   "0.00",
		})
	}

	for _, row := range rows {
		item := &items[indexBySKU[row.ProductID]]
		item.Revenue = row.Revenue.StringFixed(2)
		item.UnitsSold = row.UnitsSold
	}

	return &dto.GetSKUSalesResponse{
		Period: periodResp,
		Items:  items,
	}, nil
}
