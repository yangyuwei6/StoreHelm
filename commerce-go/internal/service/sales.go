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

func NewSalesService(sales repo.SalesRepo) *SalesService {
	return &SalesService{sales: sales}
}

// 请求包含结束日，数据库查询截止到次日零点。
func salesPeriod(req dto.SalesPeriodRequest) (repo.SalesPeriod, dto.SalesPeriodResponse) {
	return repo.SalesPeriod{
			Start: req.StartDate,
			End:   req.EndDate.AddDate(0, 0, 1),
		}, dto.SalesPeriodResponse{
			StartDate: req.StartDate.Format(time.DateOnly),
			EndDate:   req.EndDate.Format(time.DateOnly),
		}
}

func (s *SalesService) GetOverview(ctx context.Context, req dto.SalesPeriodRequest) (*dto.GetSalesOverviewResponse, error) {
	period, periodResp := salesPeriod(req)

	row, err := s.sales.GetOverview(ctx, period)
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

func (s *SalesService) GetTrend(ctx context.Context, req dto.GetSalesTrendRequest) (*dto.GetSalesTrendResponse, error) {
	period, periodResp := salesPeriod(req.SalesPeriodRequest)
	if period.End.After(period.Start.AddDate(0, 0, maxSalesTrendDays)) {
		return nil, fmt.Errorf("%w: trend period cannot exceed %d days", apierrors.ErrInvalidSalesInput, maxSalesTrendDays)
	}

	rows, err := s.sales.GetTrend(ctx, period, req.FamilyID, req.ProductID)
	if err != nil {
		return nil, err
	}

	salesByDate := make(map[string]repo.SalesTrendItem, len(rows))
	for _, row := range rows {
		salesByDate[row.Date] = row
	}

	result := &dto.GetSalesTrendResponse{Period: periodResp}
	for day := period.Start; day.Before(period.End); day = day.AddDate(0, 0, 1) {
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

func (s *SalesService) ListProductSales(ctx context.Context, req dto.ListProductSalesRequest) (*dto.ListProductSalesResponse, error) {
	period, periodResp := salesPeriod(req.SalesPeriodRequest)

	rows, hasMore, err := s.sales.ListProductSales(ctx, period, req.SortBy, req.Limit)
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

func (s *SalesService) GetSKUSales(ctx context.Context, req dto.GetSKUSalesRequest) (*dto.GetSKUSalesResponse, error) {
	period, periodResp := salesPeriod(req.SalesPeriodRequest)

	rows, err := s.sales.GetSKUSales(ctx, period, req.ProductIDs)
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
