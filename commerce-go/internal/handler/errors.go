package handler

import (
	"errors"
	"net/http"

	"github.com/gin-gonic/gin"

	"storehelm/internal/apierrors"
)

func writeAPIError(c *gin.Context, err error) {
	var status int
	switch {
	case errors.Is(err, apierrors.ErrInvalidProductInput),
		errors.Is(err, apierrors.ErrInvalidSalesInput),
		errors.Is(err, apierrors.ErrInvalidInventoryInput):
		status = http.StatusBadRequest
	case errors.Is(err, apierrors.ErrProductNotFound),
		errors.Is(err, apierrors.ErrInventoryNotFound):
		status = http.StatusNotFound
	case errors.Is(err, apierrors.ErrProductVersionConflict),
		errors.Is(err, apierrors.ErrProductSKUConflict),
		errors.Is(err, apierrors.ErrInventoryConflict),
		errors.Is(err, apierrors.ErrNoActiveWarehouse),
		errors.Is(err, apierrors.ErrMultipleActiveWarehouses):
		status = http.StatusConflict
	default:
		c.JSON(http.StatusInternalServerError, gin.H{"error": "internal server error"})
		return
	}
	c.JSON(status, gin.H{"error": err.Error()})
}
