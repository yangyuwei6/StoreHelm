package main

import (
	"flag"
	"fmt"
	"log"
	"net/http"
	"storehelm/internal/config"
	"storehelm/internal/data"
	"storehelm/internal/handler"
	"storehelm/internal/router"
	"storehelm/internal/service"
)

func main() {
	configPath := flag.String("conf", "./configs/config.yaml", "config file path")
	address := flag.String("addr", ":8080", "HTTP listen address")
	flag.Parse()

	if err := run(*configPath, *address); err != nil {
		log.Fatal(err)
	}
}

func run(configPath, address string) error {
	cfg, err := config.Load(configPath)
	if err != nil {
		return err
	}

	db, err := data.NewMySQL(cfg.Database)
	if err != nil {
		return fmt.Errorf("connect to MySQL: %w", err)
	}
	sqlDB, err := db.DB()
	if err != nil {
		return fmt.Errorf("get MySQL connection pool: %w", err)
	}
	defer sqlDB.Close()

	storage := data.NewData(db)
	productRepo := data.NewProductRepo(storage)
	salesRepo := data.NewSalesRepo(storage)

	productService := service.NewProductService(productRepo, storage)
	salesService := service.NewSalesService(salesRepo)

	products := handler.NewProductHandler(productService)
	sales := handler.NewSalesHandler(salesService)

	server := &http.Server{
		Addr:    address,
		Handler: router.SetupRouter(products, sales),
	}
	log.Printf("StoreHelm HTTP server listening on %s", address)
	return server.ListenAndServe()
}
