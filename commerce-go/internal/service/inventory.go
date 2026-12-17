package service

import (
	"context"
	"errors"
	"fmt"
	"strconv"

	"storehelm/internal/apierrors"
	"storehelm/internal/data/model"
	"storehelm/internal/dto"
	"storehelm/internal/repo"
)

type InventoryService struct {
	inventory repo.InventoryRepo
	products  repo.ProductRepo
	sales     repo.SalesRepo
	tx        repo.Transaction
}

// NewInventoryService 创建库存服务，关联商品和销售数据用于库存查询与预警。
func NewInventoryService(inventory repo.InventoryRepo, products repo.ProductRepo, sales repo.SalesRepo, tx repo.Transaction) *InventoryService {
	return &InventoryService{inventory: inventory, products: products, sales: sales, tx: tx}
}

// GetSKUInventory 批量查询指定 SKU 的库存，区分零库存、未建账和 SKU 不存在。
func (s *InventoryService) GetSKUInventory(ctx context.Context, req dto.GetSKUInventoryRequest) (*dto.GetSKUInventoryResponse, error) {
	warehouse, err := s.inventory.GetActiveWarehouse(ctx)
	if err != nil {
		return nil, err
	}
	ids := make([]int64, 0, len(req.ProductIDs))
	seen := make(map[int64]bool)
	for _, id := range req.ProductIDs {
		if !seen[id] {
			ids = append(ids, id)
			seen[id] = true
		}
	}
	rows, err := s.inventory.GetSKUInventory(ctx, warehouse.ID, ids)
	if err != nil {
		return nil, err
	}
	products, err := s.products.GetSKUsByIDs(ctx, ids)
	if err != nil {
		return nil, err
	}
	response := &dto.GetSKUInventoryResponse{
		InventoryWarehouse: toInventoryWarehouse(warehouse),
		Items:              []dto.InventoryItem{},
		MissingProductIDs:  []int64{},
	}
	for _, item := range toInventoryItems(ids, rows, products) {
		if item.MissingProduct {
			response.MissingProductIDs = append(response.MissingProductIDs, item.ProductID)
		} else {
			response.Items = append(response.Items, item)
		}
	}
	return response, nil
}

// ListInventory 按 SKU ID 升序分页查询已建账库存，可按库存数量上限筛选。
func (s *InventoryService) ListInventory(ctx context.Context, req dto.ListInventoryRequest) (*dto.ListInventoryResponse, error) {
	warehouse, err := s.inventory.GetActiveWarehouse(ctx)
	if err != nil {
		return nil, err
	}
	rows, hasMore, err := s.inventory.ListInventory(ctx, warehouse.ID, req.Cursor, req.MaxQty, req.PageSize)
	if err != nil {
		return nil, err
	}

	ids := inventoryIDs(rows)
	var products []*model.Product
	if len(ids) > 0 {
		products, err = s.products.GetSKUsByIDs(ctx, ids)
		if err != nil {
			return nil, err
		}
	}
	response := &dto.ListInventoryResponse{
		InventoryWarehouse: toInventoryWarehouse(warehouse),
		Items:              toInventoryItems(ids, rows, products),
		HasMore:            hasMore,
	}
	if hasMore {
		response.NextCursor = strconv.FormatInt(rows[len(rows)-1].ProductID, 10)
	}
	return response, nil
}

// GetInventoryAlerts 结合当前库存和本仓销量筛选预警，按命中预警的 SKU 分页返回。
func (s *InventoryService) GetInventoryAlerts(ctx context.Context, req dto.GetInventoryAlertsRequest) (*dto.GetInventoryAlertsResponse, error) {
	filter, dates := salesFilter(req.SalesPeriodRequest)
	response := &dto.GetInventoryAlertsResponse{Period: dates, Items: []dto.InventoryAlert{}}

	// 同一页的库存、目录和本仓销量共享快照。多找到一条预警才能确认还有下一页。
	err := s.tx.InTx(ctx, func(ctx context.Context) error {
		warehouse, err := s.inventory.GetActiveWarehouse(ctx)
		if err != nil {
			return err
		}
		response.InventoryWarehouse = toInventoryWarehouse(warehouse)
		filter.WarehouseID = warehouse.ID
		const batchSize = 50
		cursor := req.Cursor
		for {
			rows, hasMore, err := s.inventory.ListInventory(ctx, warehouse.ID, cursor, nil, batchSize)
			if err != nil {
				return err
			}
			if len(rows) == 0 {
				return nil
			}
			alerts, err := s.buildInventoryAlerts(ctx, rows, filter, req)
			if err != nil {
				return err
			}
			response.Items = append(response.Items, alerts...)
			if len(response.Items) > req.PageSize {
				response.Items = response.Items[:req.PageSize]
				response.HasMore = true
				response.NextCursor = strconv.FormatInt(response.Items[req.PageSize-1].ProductID, 10)
				return nil
			}
			if !hasMore {
				return nil
			}
			cursor = rows[len(rows)-1].ProductID
		}
	})
	if err != nil {
		return nil, err
	}
	return response, nil
}

// AdjustInventory 登记 SKU 出入库，在同一事务中写入流水并调整余额，按请求编号防止重复记账。
func (s *InventoryService) AdjustInventory(ctx context.Context, req dto.AdjustInventoryRequest) (*dto.AdjustInventoryResponse, error) {
	action := "stock_in"
	if req.QuantityDelta < 0 {
		action = "stock_out"
	}
	movement := &model.InventoryMovement{
		WarehouseID:   req.WarehouseID,
		ProductID:     req.ProductID,
		RequestID:     &req.RequestID,
		Action:        action,
		QuantityDelta: req.QuantityDelta,
	}

	err := s.tx.InTx(ctx, func(ctx context.Context) error {
		// 先用唯一键识别重复请求。后续校验或余额更新失败时一起回滚。
		if err := s.inventory.CreateMovement(ctx, movement); err != nil {
			return err
		}
		warehouse, err := s.inventory.GetActiveWarehouse(ctx)
		if err != nil {
			return err
		}
		if warehouse.ID != req.WarehouseID {
			return fmt.Errorf("%w: inactive warehouse", apierrors.ErrInventoryConflict)
		}
		product, err := s.products.GetSKUByID(ctx, req.ProductID)
		if err != nil {
			return err
		}
		if product.IsEnabled != 1 {
			return fmt.Errorf("%w: disabled SKU", apierrors.ErrInventoryConflict)
		}
		return s.inventory.AdjustQuantity(ctx, warehouse.ID, product.ID, req.QuantityDelta, req.ExpectedQty)
	})
	if errors.Is(err, apierrors.ErrDuplicateMovement) {
		existing, err := s.inventory.GetMovementByRequestID(ctx, req.RequestID)
		if err != nil {
			return nil, err
		}
		if existing == nil {
			return nil, apierrors.ErrDuplicateMovement
		}
		if existing.WarehouseID != req.WarehouseID || existing.ProductID != req.ProductID ||
			existing.QuantityDelta != req.QuantityDelta || existing.Action != action {
			return nil, fmt.Errorf("%w: request_id already used", apierrors.ErrInventoryConflict)
		}
	} else if err != nil {
		return nil, err
	}
	return &dto.AdjustInventoryResponse{
		WarehouseID:   req.WarehouseID,
		ProductID:     req.ProductID,
		RequestID:     req.RequestID,
		QuantityDelta: req.QuantityDelta,
		Applied:       true,
	}, nil
}

// buildInventoryAlerts 为一批库存记录补齐商品资料和本仓销量，只保留触发预警的启用 SKU。
func (s *InventoryService) buildInventoryAlerts(
	ctx context.Context, rows []*model.Inventory, filter repo.SalesFilter, req dto.GetInventoryAlertsRequest,
) ([]dto.InventoryAlert, error) {
	ids := inventoryIDs(rows)
	products, err := s.products.GetSKUsByIDs(ctx, ids)
	if err != nil {
		return nil, err
	}
	sales, err := s.sales.GetSKUSales(ctx, filter, ids)
	if err != nil {
		return nil, err
	}
	sold := make(map[int64]int64, len(sales))
	for _, row := range sales {
		sold[row.ProductID] = row.UnitsSold
	}

	salesDays := int(filter.End.Sub(filter.Start).Hours() / 24)
	var alerts []dto.InventoryAlert
	for _, item := range toInventoryItems(ids, rows, products) {
		if item.IsEnabled != 1 {
			continue
		}
		alert := evaluateInventoryAlert(item, sold[item.ProductID], salesDays, req)
		if len(alert.Alerts) > 0 {
			alerts = append(alerts, alert)
		}
	}
	return alerts, nil
}

// inventoryIDs 按库存记录的顺序提取 SKU ID，供批量查询商品和销量使用。
func inventoryIDs(rows []*model.Inventory) []int64 {
	ids := make([]int64, len(rows))
	for i, row := range rows {
		ids[i] = row.ProductID
	}
	return ids
}

// toInventoryWarehouse 提取库存查询结果中需要的仓库 ID 和名称。
func toInventoryWarehouse(warehouse *model.Warehouse) dto.InventoryWarehouse {
	return dto.InventoryWarehouse{WarehouseID: warehouse.ID, WarehouseName: warehouse.Name}
}

// toInventoryItems 按指定的 SKU 顺序合并商品资料和库存余额，未建账时余额留空。
func toInventoryItems(ids []int64, rows []*model.Inventory, products []*model.Product) []dto.InventoryItem {
	items := make([]dto.InventoryItem, 0, len(ids))
	catalog := make(map[int64]*model.Product, len(products))
	for _, p := range products {
		catalog[p.ID] = p
	}
	quantities := make(map[int64]*int64, len(rows))
	for _, row := range rows {
		quantities[row.ProductID] = &row.OnHandQty
	}
	for _, id := range ids {
		item := dto.InventoryItem{ProductID: id, OnHandQty: quantities[id]}
		if p := catalog[id]; p != nil {
			item.FamilyID = p.FamilyID
			item.Name = p.Name
			item.Unit = p.Unit
			item.IsEnabled = p.IsEnabled
		} else {
			item.MissingProduct = true
		}
		items = append(items, item)
	}
	return items
}

// evaluateInventoryAlert 估算单个 SKU 的可售天数，判断是否缺货、库存偏低、有售罄风险或可能滞销。
func evaluateInventoryAlert(item dto.InventoryItem, sold int64, salesDays int, req dto.GetInventoryAlertsRequest) dto.InventoryAlert {
	alert := dto.InventoryAlert{InventoryItem: item, UnitsSold: sold}
	qty := *item.OnHandQty
	if qty == 0 {
		alert.Alerts = []string{"out_of_stock"}
	} else if qty <= req.LowQty {
		alert.Alerts = append(alert.Alerts, "low_stock")
	}
	if sold > 0 {
		days := float64(qty) * float64(salesDays) / float64(sold)
		alert.DaysOfCover = &days
		if qty > 0 && days <= float64(req.RiskDays) {
			alert.Alerts = append(alert.Alerts, "stockout_risk")
		}
	}
	if qty >= req.SlowMinQty && sold <= req.SlowMaxSales {
		alert.Alerts = append(alert.Alerts, "slow_mover")
	}
	return alert
}
