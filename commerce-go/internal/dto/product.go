package dto

import (
	"encoding/json"
	"time"
)

type IDRequest struct {
	ID int64 `uri:"id" binding:"gt=0"`
}

type CreateProductRequest struct {
	FamilyID *int64  `json:"family_id" binding:"omitempty,gt=0"`
	SKUCode  string  `json:"sku_code" binding:"required,max=64"`
	Name     string  `json:"name" binding:"required,max=128"`
	Category string  `json:"category" binding:"required_without=FamilyID,excluded_with=FamilyID,max=64"`
	Unit     string  `json:"unit" binding:"required,max=16"`
	UnitCost float64 `json:"unit_cost" binding:"gte=0,lte=9999999999.99"`
}

type UpdateSKURequest struct {
	Name      *string  `json:"name,omitempty" binding:"omitempty,min=1,max=128"`
	Unit      *string  `json:"unit,omitempty" binding:"omitempty,min=1,max=16"`
	UnitCost  *float64 `json:"unit_cost,omitempty" binding:"omitempty,gte=0,lte=9999999999.99"`
	IsEnabled *int32   `json:"is_enabled,omitempty" binding:"omitempty,oneof=0 1"`
}

type PaginationRequest struct {
	Cursor   int64 `form:"cursor" json:"cursor" binding:"gte=0"`
	PageSize int   `form:"page_size,default=20" json:"page_size" binding:"min=1,max=100"`
}

type ListSKUsResponse struct {
	Items      []*SKUResponse `json:"items"`
	NextCursor string         `json:"next_cursor"`
	HasMore    bool           `json:"has_more"`
}

type ListProductsRequest struct {
	PaginationRequest
	Keyword        string `form:"keyword"`
	Category       string `form:"category"`
	ContentQuality string `form:"content_quality" binding:"omitempty,oneof=good needs_work poor"`
}

type ProductSearchItem struct {
	ID             int64   `json:"id"`
	Name           string  `json:"name"`
	Category       string  `json:"category"`
	ContentQuality *string `json:"content_quality"`
}

type ListProductsResponse struct {
	Items      []ProductSearchItem `json:"items"`
	NextCursor string              `json:"next_cursor"`
	HasMore    bool                `json:"has_more"`
}

type GetProductDetailResponse struct {
	ID               int64           `json:"id"`
	Name             string          `json:"name"`
	Category         string          `json:"category"`
	ShortDescription *string         `json:"short_description"`
	LongDescription  *string         `json:"long_description"`
	ImageURL         *string         `json:"image_url"`
	ContentQuality   *string         `json:"content_quality"`
	Version          int64           `json:"version"`
	GmtCreate        time.Time       `json:"gmt_create"`
	GmtModified      time.Time       `json:"gmt_modified"`
	Attributes       json.RawMessage `json:"attributes"`
	Variants         []*SKUResponse  `json:"variants"`
}

type SKUResponse struct {
	ID           int64           `json:"id"`
	FamilyID     int64           `json:"family_id"`
	SKUCode      string          `json:"sku_code"`
	Name         string          `json:"name"`
	Unit         string          `json:"unit"`
	UnitCost     float64         `json:"unit_cost"`
	Price        *float64        `json:"price"`
	ImageURL     *string         `json:"image_url"`
	IsEnabled    int32           `json:"is_enabled"`
	GmtCreate    time.Time       `json:"gmt_create"`
	GmtModified  time.Time       `json:"gmt_modified"`
	Attributes   json.RawMessage `json:"attributes"`
	OptionValues json.RawMessage `json:"option_values"`
}

type UpdateProductRequest struct {
	ExpectedVersion  int64                      `json:"expected_version" binding:"gt=0"`
	Name             *string                    `json:"name,omitempty" binding:"omitempty,min=1,max=128"`
	Category         *string                    `json:"category,omitempty" binding:"omitempty,min=1,max=64"`
	ShortDescription *string                    `json:"short_description,omitempty" binding:"omitempty,max=500"`
	LongDescription  *string                    `json:"long_description,omitempty" binding:"omitempty,max=5000"`
	ImageURL         *string                    `json:"image_url,omitempty" binding:"omitempty,max=2048"`
	Attributes       map[string]json.RawMessage `json:"attributes,omitempty"` // JSON Merge Patch：null 删除对应键，空对象忽略
	ContentQuality   *string                    `json:"content_quality,omitempty" binding:"omitempty,oneof=good needs_work poor"`
}
