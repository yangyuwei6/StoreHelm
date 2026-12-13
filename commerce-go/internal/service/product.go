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

func NewProductService(products repo.ProductRepo, tx repo.Transaction) *ProductService {
	return &ProductService{products: products, tx: tx}
}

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

func (s *ProductService) GetSKUByID(ctx context.Context, id int64) (*dto.SKUResponse, error) {
	sku, err := s.products.GetSKUByID(ctx, id)
	if err != nil {
		return nil, err
	}
	return toSKUResponse(sku), nil
}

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

func (s *ProductService) ListProducts(ctx context.Context, req dto.ListProductsRequest) (*dto.ListProductsResponse, error) {
	items, hasMore, err := s.products.ListProductFamilies(ctx, req.Cursor, req.PageSize, req.Keyword, req.Category, req.ContentQuality)
	if err != nil {
		return nil, err
	}
	response := &dto.ListProductsResponse{Items: items, HasMore: hasMore}
	if hasMore {
		response.NextCursor = strconv.FormatInt(items[len(items)-1].ID, 10)
	}
	return response, nil
}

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
		ProductFamily: family,
		Attributes:    toRawJSON(family.Attributes),
		Variants:      toSKUResponses(skus),
	}, nil
}

func toSKUResponses(skus []*model.Product) []*dto.SKUResponse {
	items := make([]*dto.SKUResponse, len(skus))
	for i, sku := range skus {
		items[i] = toSKUResponse(sku)
	}
	return items
}

func toSKUResponse(sku *model.Product) *dto.SKUResponse {
	return &dto.SKUResponse{
		Product:      sku,
		Attributes:   toRawJSON(sku.Attributes),
		OptionValues: toRawJSON(sku.OptionValues),
	}
}

func toRawJSON(value *string) json.RawMessage {
	if value == nil {
		return nil
	}
	return json.RawMessage(*value)
}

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
