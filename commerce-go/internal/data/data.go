package data

import (
	"gorm.io/driver/mysql"
	"gorm.io/gorm"

	"storehelm/internal/config"
	"storehelm/internal/data/query"
)

type Data struct {
	db        *gorm.DB
	baseQuery *query.Query
}

func NewData(db *gorm.DB) *Data {
	return &Data{db: db, baseQuery: query.Use(db)}
}

func NewMySQL(cfg config.DatabaseConfig) (*gorm.DB, error) {
	return gorm.Open(mysql.Open(cfg.DSN), &gorm.Config{TranslateError: true})
}
