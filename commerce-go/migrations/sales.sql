SET NAMES utf8mb4;

-- 销售订单表
CREATE TABLE sales_orders (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '销售订单主键ID',
    order_no VARCHAR(64) COLLATE utf8mb4_0900_bin NOT NULL COMMENT '销售订单唯一编号',
    warehouse_id BIGINT UNSIGNED NOT NULL COMMENT '履约仓库ID',
    status VARCHAR(16) COLLATE utf8mb4_0900_bin NOT NULL DEFAULT 'pending' COMMENT '销售状态：pending-待出库，shipped-已出库，cancelled-已取消',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    shipped_at DATETIME NULL COMMENT '整单出库时间，用于统计销量',

    PRIMARY KEY (id),
    UNIQUE KEY uk_sales_orders_order_no (order_no),
    KEY idx_sales_orders_status_id (status, id),
    KEY idx_sales_orders_warehouse_id (warehouse_id, id),
    KEY idx_sales_orders_shipped_at (shipped_at),
    CONSTRAINT chk_sales_orders_status CHECK (status IN ('pending', 'shipped', 'cancelled'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
COMMENT='销售订单表';

-- 销售订单商品明细表
CREATE TABLE sales_order_details (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '销售明细主键ID',
    order_id BIGINT UNSIGNED NOT NULL COMMENT '销售订单ID',
    product_id BIGINT UNSIGNED NOT NULL COMMENT '商品ID',
    quantity BIGINT NOT NULL COMMENT '订购数量，按商品基本计量单位记录',
    family_id BIGINT UNSIGNED NOT NULL COMMENT '成交时所属商品族ID',
    product_name VARCHAR(255) NOT NULL COMMENT '成交时的商品族名称',
    category VARCHAR(64) NOT NULL COMMENT '成交时所属品类',
    unit_price DECIMAL(12, 2) UNSIGNED NOT NULL COMMENT '实际成交单价',

    PRIMARY KEY (id),
    UNIQUE KEY uk_sales_order_details_order_product (order_id, product_id),
    KEY idx_sales_order_details_product_id (product_id),
    CONSTRAINT chk_sales_order_details_quantity CHECK (quantity > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
COMMENT='销售订单商品明细表';
