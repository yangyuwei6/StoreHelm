package apierrors

import "errors"

var (
	ErrNoActiveWarehouse        = errors.New("no active warehouse")
	ErrMultipleActiveWarehouses = errors.New("multiple active warehouses")
	ErrInventoryNotFound        = errors.New("inventory not found")
	ErrInventoryConflict        = errors.New("inventory conflict")
	ErrDuplicateMovement        = errors.New("duplicate inventory movement")
	ErrInvalidInventoryInput    = errors.New("invalid inventory input")
	ErrInvalidSalesInput        = errors.New("invalid sales input")
	ErrProductVersionConflict   = errors.New("product changed or no longer exists")
	ErrInvalidProductInput      = errors.New("invalid product input")
	ErrProductNotFound          = errors.New("product not found")
	ErrProductSKUConflict       = errors.New("product SKU already exists")
)
