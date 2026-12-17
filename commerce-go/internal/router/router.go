package router

import (
	"github.com/gin-gonic/gin"

	"storehelm/internal/handler"
)

func SetupRouter(productHandler *handler.ProductHandler, salesHandler *handler.SalesHandler, inventoryHandler *handler.InventoryHandler) *gin.Engine {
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

		// 库存模块
		inventory := api.Group("/inventory")
		{
			inventory.GET("/skus", inventoryHandler.GetSKUInventory)
			inventory.GET("/balances", inventoryHandler.ListInventory)
			inventory.GET("/alerts", inventoryHandler.GetInventoryAlerts)
			inventory.POST("/adjustments", inventoryHandler.AdjustInventory)
		}

		// 销售模块
		sales := api.Group("/sales")
		{
			sales.GET("/overview", salesHandler.GetOverview)
			sales.GET("/trend", salesHandler.GetTrend)
			sales.GET("/products", salesHandler.ListProductSales)
			sales.GET("/skus", salesHandler.GetSKUSales)
		}
	}
	return r
}
