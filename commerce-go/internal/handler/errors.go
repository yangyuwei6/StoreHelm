package handler

import (
	"errors"
	"net/http"

	"github.com/gin-gonic/gin"

	"storehelm/internal/apierrors"
)

func writeAPIError(c *gin.Context, err error) {
	if errors.Is(err, apierrors.ErrProductVersionConflict) {
		c.JSON(http.StatusConflict, gin.H{"error": apierrors.ErrProductVersionConflict.Error()})
		return
	}
	if errors.Is(err, apierrors.ErrInvalidProductInput) || errors.Is(err, apierrors.ErrInvalidSalesInput) {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	if errors.Is(err, apierrors.ErrProductNotFound) {
		c.JSON(http.StatusNotFound, gin.H{"error": apierrors.ErrProductNotFound.Error()})
		return
	}
	if errors.Is(err, apierrors.ErrProductSKUConflict) {
		c.JSON(http.StatusConflict, gin.H{"error": apierrors.ErrProductSKUConflict.Error()})
		return
	}
	c.JSON(http.StatusInternalServerError, gin.H{"error": "internal server error"})
}
