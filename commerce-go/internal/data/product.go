package data

import (
	"context"
	"errors"

	"gorm.io/gen/field"
	"gorm.io/gorm"

	"storehelm/internal/apierrors"
	"storehelm/internal/data/model"
	"storehelm/internal/repo"
)

type productRepo struct {
	data *Data
}

func NewProductRepo(data *Data) repo.ProductRepo {
	return &productRepo{data: data}
}

func (r *productRepo) CreateFamily(ctx context.Context, family *model.ProductFamily) error {
	return r.data.Query(ctx).ProductFamily.WithContext(ctx).Create(family)
}

func (r *productRepo) CreateSKU(ctx context.Context, sku *model.Product) (*model.Product, error) {
	err := r.data.Query(ctx).Product.WithContext(ctx).Create(sku)
	if errors.Is(err, gorm.ErrDuplicatedKey) {
		return nil, apierrors.ErrProductSKUConflict
	}
	if err != nil {
		return nil, err
	}
	return r.GetSKUByID(ctx, sku.ID)
}

func (r *productRepo) GetSKUsByIDs(ctx context.Context, ids []int64) ([]*model.Product, error) {
	product := r.data.Query(ctx).Product
	return product.WithContext(ctx).Where(product.ID.In(ids...)).Find()
}

// GetSKUByID 根据 ID 查询 SKU。
func (r *productRepo) GetSKUByID(ctx context.Context, id int64) (*model.Product, error) {
	products := r.data.Query(ctx).Product
	product, err := products.WithContext(ctx).Where(products.ID.Eq(id)).First()
	if errors.Is(err, gorm.ErrRecordNotFound) {
		return nil, apierrors.ErrProductNotFound
	}
	return product, err
}

// ListSKUs 按 ID 升序查询游标之后的 SKU。
func (r *productRepo) ListSKUs(ctx context.Context, cursor int64, limit int) ([]*model.Product, bool, error) {
	product := r.data.Query(ctx).Product
	items, err := product.WithContext(ctx).
		Where(product.ID.Gt(cursor)).
		Order(product.ID.Asc()).
		Limit(limit + 1).
		Find()
	if err != nil {
		return nil, false, err
	}

	hasMore := len(items) > limit
	if hasMore {
		items = items[:limit]
	}
	return items, hasMore, nil
}

// UpdateSKU 按 ID 保存请求提供的 SKU 字段。
func (r *productRepo) UpdateSKU(ctx context.Context, id int64, changes map[string]any) error {
	p := r.data.Query(ctx).Product
	result, err := p.WithContext(ctx).Where(p.ID.Eq(id)).Updates(changes)
	if err != nil {
		return err
	}
	// MySQL 写入原值也可能返回零行，此时才检查 SKU 是否存在。
	if result.RowsAffected == 0 {
		_, err = r.GetSKUByID(ctx, id)
	}
	return err
}

func (r *productRepo) ListProductFamilies(ctx context.Context, cursor int64, limit int, keyword, category, contentQuality string) ([]repo.ProductSearchItem, bool, error) {
	family := r.data.Query(ctx).ProductFamily
	catalog := family.WithContext(ctx).Select(family.ID, family.Name, family.Category, family.ContentQuality).
		Where(family.ID.Gt(cursor))
	if category != "" {
		catalog = catalog.Where(family.Category.Eq(category))
	}
	if contentQuality != "" {
		catalog = catalog.Where(family.ContentQuality.Eq(contentQuality))
	}
	if keyword != "" {
		catalog = catalog.Where(field.NewUnsafeFieldRaw(`(
			LOCATE(?, product_family.name) > 0 OR EXISTS (
				SELECT 1 FROM product AS sku
				WHERE sku.family_id = product_family.id
					AND (LOCATE(?, sku.name) > 0 OR LOCATE(?, sku.sku_code) > 0)
			)
		)`, keyword, keyword, keyword))
	}

	items := []repo.ProductSearchItem{}
	if err := catalog.Order(family.ID.Asc()).Limit(limit + 1).Scan(&items); err != nil {
		return nil, false, err
	}

	hasMore := len(items) > limit
	if hasMore {
		items = items[:limit]
	}
	return items, hasMore, nil
}

func (r *productRepo) GetFamilyByID(ctx context.Context, id int64) (*model.ProductFamily, error) {
	family := r.data.Query(ctx).ProductFamily
	item, err := family.WithContext(ctx).Where(family.ID.Eq(id)).First()
	if errors.Is(err, gorm.ErrRecordNotFound) {
		return nil, apierrors.ErrProductNotFound
	}
	return item, err
}

func (r *productRepo) ListSKUsByFamilyID(ctx context.Context, familyID int64) ([]*model.Product, error) {
	product := r.data.Query(ctx).Product
	return product.WithContext(ctx).Where(product.FamilyID.Eq(familyID)).Order(product.ID.Asc()).Find()
}

func (r *productRepo) UpdateFamily(ctx context.Context, id, expectedVersion int64, changes map[string]any) error {
	family := r.data.Query(ctx).ProductFamily
	if patch, ok := changes["attributes"]; ok {
		changes["attributes"] = gorm.Expr(
			"JSON_MERGE_PATCH(COALESCE(attributes, JSON_OBJECT()), ?)", patch,
		)
	}
	changes["version"] = gorm.Expr("version + 1")
	result, err := family.WithContext(ctx).
		Where(family.ID.Eq(id), family.Version.Eq(expectedVersion)).
		Updates(changes)
	if err != nil {
		return err
	}
	if result.RowsAffected == 0 {
		return apierrors.ErrProductVersionConflict
	}
	return nil
}
