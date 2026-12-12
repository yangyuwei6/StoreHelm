package main

import (
	"flag"

	"gorm.io/driver/mysql"
	"gorm.io/gen"
	"gorm.io/gorm"

	"storehelm/internal/config"
)

func main() {
	conf := flag.String("conf", "./configs/config.yaml", "config file path")
	dsn := flag.String("dsn", "", "database DSN override for code generation")
	out := flag.String("out", "./internal/data/query", "generated query output path")
	flag.Parse()

	if *dsn == "" {
		cfg, err := config.Load(*conf)
		if err != nil {
			panic(err)
		}
		*dsn = cfg.Database.DSN
	}
	db, err := gorm.Open(mysql.Open(*dsn))
	if err != nil {
		panic(err)
	}

	generator := gen.NewGenerator(gen.Config{
		OutPath:       *out,
		Mode:          gen.WithDefaultQuery | gen.WithQueryInterface,
		FieldNullable: true,
	})
	generator.UseDB(db)
	generator.ApplyBasic(
		generator.GenerateModel("product_family"),
		generator.GenerateModel("product"),
	)
	generator.Execute()
}
