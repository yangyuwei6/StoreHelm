package service

import (
	"context"
	"encoding/json"
	"fmt"
	"strconv"

	"storehelm/internal/apierrors"
	"storehelm/internal/data/model"
	"storehelm/internal/dto"
	"storehelm/internal/repo"
)

var errNoProductFields = fmt.Errorf("%w: at least one editable field is required", apierrors.ErrInvalidProductInput)

type ProductService struct {
	products repo.ProductRepo
	tx       repo.Transaction
}

// NewProductService 创建商品服务，负责商品族和 SKU 的管理。
func NewProductService(products repo.ProductRepo, tx repo.Transaction) *ProductService {
	return &ProductService{products: products, tx: tx}
}

// CreateProduct 创建 SKU，未指定所属商品族时同时创建商品族。
func (s *ProductService) CreateProduct(ctx context.Context, req dto.CreateProductRequest) (*dto.SKUResponse, error) {
	var created *model.Product
	err := s.tx.InTx(ctx, func(ctx context.Context) error {
		var familyID int64
		if req.FamilyID == nil {
			family := &model.ProductFamily{Name: req.Name, Category: req.Category}
			if err := s.products.CreateFamily(ctx, family); err != nil {
				return err
			}
			familyID = family.ID
		} else {
			familyID = *req.FamilyID
			if _, err := s.products.GetFamilyByID(ctx, familyID); err != nil {
				return err
			}
		}

		var err error
		created, err = s.products.CreateSKU(ctx, &model.Product{
			FamilyID: familyID,
			SkuCode:  req.SKUCode,
			Name:     req.Name,
			Unit:     req.Unit,
			UnitCost: req.UnitCost,
		})
		return err
	})
	if err != nil {
		return nil, err
	}
	return toSKUResponse(created), nil
}

// GetSKUByID 根据 SKU ID 查询单个规格的详细资料。
func (s *ProductService) GetSKUByID(ctx context.Context, id int64) (*dto.SKUResponse, error) {
	sku, err := s.products.GetSKUByID(ctx, id)
	if err != nil {
		return nil, err
	}
	return toSKUResponse(sku), nil
}

// ListSKUs 按 SKU ID 升序分页查询商品规格。
func (s *ProductService) ListSKUs(ctx context.Context, req dto.PaginationRequest) (*dto.ListSKUsResponse, error) {
	items, hasMore, err := s.products.ListSKUs(ctx, req.Cursor, req.PageSize)
	if err != nil {
		return nil, err
	}
	response := &dto.ListSKUsResponse{Items: toSKUResponses(items), HasMore: hasMore}
	if hasMore {
		response.NextCursor = strconv.FormatInt(items[len(items)-1].ID, 10)
	}
	return response, nil
}

// UpdateSKU 更新指定 SKU 的名称、单位、成本或启用状态，未提交的字段保持不变。
func (s *ProductService) UpdateSKU(ctx context.Context, id int64, req dto.UpdateSKURequest) error {
	changes := make(map[string]any, 4)
	if req.Name != nil {
		changes["name"] = *req.Name
	}
	if req.Unit != nil {
		changes["unit"] = *req.Unit
	}
	if req.UnitCost != nil {
		changes["unit_cost"] = *req.UnitCost
	}
	if req.IsEnabled != nil {
		changes["is_enabled"] = *req.IsEnabled
	}
	if len(changes) == 0 {
		return errNoProductFields
	}

	return s.products.UpdateSKU(ctx, id, changes)
}

// ListProducts 按关键词、类目和资料质量分页搜索商品族，匹配到 SKU 时返回所属商品族。
func (s *ProductService) ListProducts(ctx context.Context, req dto.ListProductsRequest) (*dto.ListProductsResponse, error) {
	items, hasMore, err := s.products.ListProductFamilies(ctx, req.Cursor, req.PageSize, req.Keyword, req.Category, req.ContentQuality)
	if err != nil {
		return nil, err
	}
	response := &dto.ListProductsResponse{Items: make([]dto.ProductSearchItem, len(items)), HasMore: hasMore}
	for i, item := range items {
		response.Items[i] = dto.ProductSearchItem{
			ID:             item.ID,
			Name:           item.Name,
			Category:       item.Category,
			ContentQuality: item.ContentQuality,
		}
	}
	if hasMore {
		response.NextCursor = strconv.FormatInt(items[len(items)-1].ID, 10)
	}
	return response, nil
}

// GetProductDetail 根据商品族 ID 查询商品的共享资料和全部 SKU。
func (s *ProductService) GetProductDetail(ctx context.Context, id int64) (*dto.GetProductDetailResponse, error) {
	family, err := s.products.GetFamilyByID(ctx, id)
	if err != nil {
		return nil, err
	}
	skus, err := s.products.ListSKUsByFamilyID(ctx, id)
	if err != nil {
		return nil, err
	}

	return &dto.GetProductDetailResponse{
		ID:               family.ID,
		Name:             family.Name,
		Category:         family.Category,
		ShortDescription: family.ShortDescription,
		LongDescription:  family.LongDescription,
		ImageURL:         family.ImageURL,
		ContentQuality:   family.ContentQuality,
		Version:          family.Version,
		GmtCreate:        family.GmtCreate,
		GmtModified:      family.GmtModified,
		Attributes:       toRawJSON(family.Attributes),
		Variants:         toSKUResponses(skus),
	}, nil
}

// toSKUResponses 按原顺序将一组 SKU 转为接口返回的规格列表。
func toSKUResponses(skus []*model.Product) []*dto.SKUResponse {
	items := make([]*dto.SKUResponse, len(skus))
	for i, sku := range skus {
		items[i] = toSKUResponse(sku)
	}
	return items
}

// toSKUResponse 将单个 SKU 转为接口返回的规格详情。
func toSKUResponse(sku *model.Product) *dto.SKUResponse {
	return &dto.SKUResponse{
		ID:           sku.ID,
		FamilyID:     sku.FamilyID,
		SKUCode:      sku.SkuCode,
		Name:         sku.Name,
		Unit:         sku.Unit,
		UnitCost:     sku.UnitCost,
		Price:        sku.Price,
		ImageURL:     sku.ImageURL,
		IsEnabled:    sku.IsEnabled,
		GmtCreate:    sku.GmtCreate,
		GmtModified:  sku.GmtModified,
		Attributes:   toRawJSON(sku.Attributes),
		OptionValues: toRawJSON(sku.OptionValues),
	}
}

// toRawJSON 将数据库中的 JSON 字符串转为原始 JSON，避免在响应中被再次转义。
func toRawJSON(value *string) json.RawMessage {
	if value == nil {
		return nil
	}
	return json.RawMessage(*value)
}

// UpdateProduct 按预期版本更新商品族的共享资料，版本不一致时拒绝更新。
func (s *ProductService) UpdateProduct(ctx context.Context, id int64, req dto.UpdateProductRequest) error {
	changes := make(map[string]any, 7)
	if req.Name != nil {
		changes["name"] = *req.Name
	}
	if req.Category != nil {
		changes["category"] = *req.Category
	}
	if req.ShortDescription != nil {
		changes["short_description"] = *req.ShortDescription
	}
	if req.LongDescription != nil {
		changes["long_description"] = *req.LongDescription
	}
	if req.ImageURL != nil {
		changes["image_url"] = *req.ImageURL
	}
	if req.ContentQuality != nil {
		changes["content_quality"] = *req.ContentQuality
	}
	if len(req.Attributes) > 0 {
		attributes, err := json.Marshal(req.Attributes)
		if err != nil {
			return fmt.Errorf("%w: invalid product attributes", apierrors.ErrInvalidProductInput)
		}
		changes["attributes"] = string(attributes)
	}
	if len(changes) == 0 {
		return errNoProductFields
	}
	return s.products.UpdateFamily(ctx, id, req.ExpectedVersion, changes)
}
