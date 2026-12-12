package router

import (
	"github.com/gin-gonic/gin"

	"storehelm/internal/handler"
)

func SetupRouter(productHandler *handler.ProductHandler) *gin.Engine {
	gin.EnableJsonDecoderDisallowUnknownFields()
	r := gin.Default()

	// API 路由
	api := r.Group("/api/v1")
	{
		// 商品模块
		products := api.Group("/products")
		{
			products.GET("", productHandler.ListProducts)
			products.POST("", productHandler.CreateProduct)
			products.GET("/:id", productHandler.GetProductDetail)
			products.PATCH("/:id", productHandler.UpdateProduct)
		}

		skus := api.Group("/skus")
		{
			skus.GET("", productHandler.ListSKUs)
			skus.GET("/:id", productHandler.GetSKUByID)
			skus.PATCH("/:id", productHandler.UpdateSKU)
		}
	}
	return r
}
