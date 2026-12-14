package apierrors

import "errors"

var (
	ErrInvalidSalesInput      = errors.New("invalid sales input")
	ErrProductVersionConflict = errors.New("product changed or no longer exists")
	ErrInvalidProductInput    = errors.New("invalid product input")
	ErrProductNotFound        = errors.New("product not found")
	ErrProductSKUConflict     = errors.New("product SKU already exists")
)
