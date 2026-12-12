package handler

import (
	"net/http"

	"github.com/gin-gonic/gin"

	"storehelm/internal/dto"
	"storehelm/internal/service"
)

type ProductHandler struct {
	products *service.ProductService
}

func NewProductHandler(products *service.ProductService) *ProductHandler {
	return &ProductHandler{products: products}
}

func (h *ProductHandler) CreateProduct(c *gin.Context) {
	var req dto.CreateProductRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	product, err := h.products.CreateProduct(c.Request.Context(), req)
	if err != nil {
		writeAPIError(c, err)
		return
	}

	c.JSON(http.StatusCreated, product)
}

func (h *ProductHandler) GetSKUByID(c *gin.Context) {
	var path dto.SKUIDRequest
	if err := c.ShouldBindUri(&path); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "invalid SKU ID"})
		return
	}

	product, err := h.products.GetSKUByID(c.Request.Context(), path.ID)
	if err != nil {
		writeAPIError(c, err)
		return
	}

	c.JSON(http.StatusOK, product)
}

func (h *ProductHandler) ListSKUs(c *gin.Context) {
	var req dto.PaginationRequest
	if err := c.ShouldBindQuery(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	page, err := h.products.ListSKUs(c.Request.Context(), req)
	if err != nil {
		writeAPIError(c, err)
		return
	}

	c.JSON(http.StatusOK, page)
}

func (h *ProductHandler) UpdateSKU(c *gin.Context) {
	var path dto.SKUIDRequest
	if err := c.ShouldBindUri(&path); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "invalid SKU ID"})
		return
	}

	var req dto.UpdateSKURequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	err := h.products.UpdateSKU(c.Request.Context(), path.ID, req)
	if err != nil {
		writeAPIError(c, err)
		return
	}

	c.Status(http.StatusNoContent)
}

func (h *ProductHandler) ListProducts(c *gin.Context) {
	var req dto.ListProductsRequest
	if err := c.ShouldBindQuery(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	page, err := h.products.ListProducts(c.Request.Context(), req)
	if err != nil {
		writeAPIError(c, err)
		return
	}
	c.JSON(http.StatusOK, page)
}

func (h *ProductHandler) GetProductDetail(c *gin.Context) {
	var path dto.ProductIDRequest
	if err := c.ShouldBindUri(&path); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "invalid product family ID"})
		return
	}

	detail, err := h.products.GetProductDetail(c.Request.Context(), path.ID)
	if err != nil {
		writeAPIError(c, err)
		return
	}
	c.JSON(http.StatusOK, detail)
}

func (h *ProductHandler) UpdateProduct(c *gin.Context) {
	var path dto.ProductIDRequest
	if err := c.ShouldBindUri(&path); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "invalid product family ID"})
		return
	}
	var req dto.UpdateProductRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	if err := h.products.UpdateProduct(c.Request.Context(), path.ID, req); err != nil {
		writeAPIError(c, err)
		return
	}
	c.Status(http.StatusNoContent)
}
