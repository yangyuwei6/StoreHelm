package dto

import "time"

type SalesPeriodRequest struct {
	StartDate time.Time `form:"start_date" time_format:"2006-01-02" time_location:"Asia/Shanghai" binding:"required"`
	EndDate   time.Time `form:"end_date" time_format:"2006-01-02" time_location:"Asia/Shanghai" binding:"required,gtefield=StartDate"`
}

type SalesPeriodResponse struct {
	StartDate string `json:"start_date"`
	EndDate   string `json:"end_date"`
}

type GetSalesOverviewResponse struct {
	Period            SalesPeriodResponse `json:"period"`
	Revenue           string              `json:"revenue"`
	Orders            int64               `json:"orders"`
	UnitsSold         int64               `json:"units_sold"`
	AverageOrderValue *string             `json:"average_order_value"`
}

type GetSalesTrendRequest struct {
	SalesPeriodRequest
	FamilyID  *int64 `form:"family_id" binding:"omitempty,gt=0,excluded_with=ProductID"`
	ProductID *int64 `form:"product_id" binding:"omitempty,gt=0"`
}

type GetSalesTrendResponse struct {
	Period SalesPeriodResponse `json:"period"`
	Items  []SalesTrendItem    `json:"items"`
}

type SalesTrendItem struct {
	Date      string `json:"date"`
	Revenue   string `json:"revenue"`
	Orders    int64  `json:"orders"`
	UnitsSold int64  `json:"units_sold"`
}

type ListProductSalesRequest struct {
	SalesPeriodRequest
	SortBy string `form:"sort_by,default=revenue" binding:"oneof=revenue units_sold"`
	Limit  int    `form:"limit,default=10" binding:"min=1,max=25"`
}

type ListProductSalesResponse struct {
	Period  SalesPeriodResponse `json:"period"`
	Items   []ProductSalesItem  `json:"items"`
	HasMore bool                `json:"has_more"`
}

type ProductSalesItem struct {
	FamilyID  int64  `json:"family_id"`
	Name      string `json:"name"`
	Revenue   string `json:"revenue"`
	UnitsSold int64  `json:"units_sold"`
}

type GetSKUSalesRequest struct {
	SalesPeriodRequest
	ProductIDs []int64 `form:"product_ids" binding:"required,min=1,max=50,dive,gt=0"`
}

type GetSKUSalesResponse struct {
	Period SalesPeriodResponse `json:"period"`
	Items  []SKUSalesItem      `json:"items"`
}

type SKUSalesItem struct {
	ProductID int64  `json:"product_id"`
	Revenue   string `json:"revenue"`
	UnitsSold int64  `json:"units_sold"`
}
