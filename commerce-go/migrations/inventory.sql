SET NAMES utf8mb4;

-- 仓库库存表
CREATE TABLE inventories (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '库存记录主键ID',
    warehouse_id BIGINT UNSIGNED NOT NULL COMMENT '仓库ID',
    product_id BIGINT UNSIGNED NOT NULL COMMENT '商品ID',
    on_hand_qty BIGINT NOT NULL DEFAULT 0 COMMENT '仓内实物量',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',

    PRIMARY KEY (id),
    UNIQUE KEY uk_inventories_warehouse_product (warehouse_id, product_id),
    KEY idx_inventories_product_id (product_id, id),

    CONSTRAINT chk_inventories_on_hand_qty CHECK (on_hand_qty >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
COMMENT='仓库SKU库存余额表';

-- 实物库存流水
CREATE TABLE inventory_movements (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '库存流水主键ID',
    warehouse_id BIGINT UNSIGNED NOT NULL COMMENT '变动仓库ID',
    product_id BIGINT UNSIGNED NOT NULL COMMENT '商品ID',
    request_id VARCHAR(64) COLLATE utf8mb4_0900_bin NULL COMMENT '库存变动幂等请求编号',
    sales_order_detail_id BIGINT UNSIGNED NULL COMMENT '销售明细ID，仅销售出库流水填写',
    action VARCHAR(24) COLLATE utf8mb4_0900_bin NOT NULL COMMENT '业务动作：stock_in-入库，stock_out-出库，sales_ship-销售出库',
    quantity_delta BIGINT NOT NULL COMMENT '实物库存变动量，入库为正，出库为负',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '流水记账时间',

    PRIMARY KEY (id),
    UNIQUE KEY uk_inventory_movements_request_id (request_id),
    UNIQUE KEY uk_inventory_movements_sales_order_detail (sales_order_detail_id),
    KEY idx_inventory_movements_warehouse_product_id (warehouse_id, product_id, id),
    KEY idx_inventory_movements_product_id (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
COMMENT='实物库存增减流水表';
