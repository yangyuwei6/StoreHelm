package dto

type GetSKUInventoryRequest struct {
	ProductIDs []int64 `form:"product_ids" binding:"required,min=1,max=50,dive,gt=0"`
}

type InventoryPage struct {
	Cursor   int64 `form:"cursor" binding:"gte=0"`
	PageSize int   `form:"page_size,default=20" binding:"min=1,max=50"`
}

type ListInventoryRequest struct {
	InventoryPage
	MaxQty *int64 `form:"max_qty" binding:"omitempty,gte=0"`
}

type GetInventoryAlertsRequest struct {
	SalesPeriodRequest
	InventoryPage
	LowQty       int64 `form:"low_qty,default=5" binding:"gte=0"`
	RiskDays     int   `form:"risk_days,default=7" binding:"min=1,max=365"`
	SlowMinQty   int64 `form:"slow_min_qty,default=1" binding:"gt=0"`
	SlowMaxSales int64 `form:"slow_max_sales" binding:"gte=0"`
}

type InventoryWarehouse struct {
	WarehouseID   int64  `json:"warehouse_id"`
	WarehouseName string `json:"warehouse_name"`
}

type InventoryItem struct {
	ProductID      int64  `json:"product_id"`
	FamilyID       int64  `json:"family_id"`
	Name           string `json:"name"`
	Unit           string `json:"unit"`
	IsEnabled      int32  `json:"is_enabled"`
	OnHandQty      *int64 `json:"on_hand_qty"`
	MissingProduct bool   `json:"missing_product,omitempty"`
}

type GetSKUInventoryResponse struct {
	InventoryWarehouse
	Items             []InventoryItem `json:"items"`
	MissingProductIDs []int64         `json:"missing_product_ids"`
}

type ListInventoryResponse struct {
	InventoryWarehouse
	Items      []InventoryItem `json:"items"`
	HasMore    bool            `json:"has_more"`
	NextCursor string          `json:"next_cursor,omitempty"`
}

type InventoryAlert struct {
	InventoryItem
	UnitsSold   int64    `json:"units_sold"`
	DaysOfCover *float64 `json:"days_of_cover"`
	Alerts      []string `json:"alerts"`
}

type GetInventoryAlertsResponse struct {
	InventoryWarehouse
	Period     SalesPeriodResponse `json:"period"`
	Items      []InventoryAlert    `json:"items"`
	HasMore    bool                `json:"has_more"`
	NextCursor string              `json:"next_cursor,omitempty"`
}

type AdjustInventoryRequest struct {
	WarehouseID   int64  `json:"warehouse_id" binding:"gt=0"`
	ProductID     int64  `json:"product_id" binding:"gt=0"`
	QuantityDelta int64  `json:"quantity_delta" binding:"required"`
	ExpectedQty   *int64 `json:"expected_qty" binding:"omitempty,gte=0"`
	RequestID     string `json:"request_id" binding:"required,max=64"`
}

type AdjustInventoryResponse struct {
	WarehouseID   int64  `json:"warehouse_id"`
	ProductID     int64  `json:"product_id"`
	QuantityDelta int64  `json:"quantity_delta"`
	RequestID     string `json:"request_id"`
	Applied       bool   `json:"applied"`
}
