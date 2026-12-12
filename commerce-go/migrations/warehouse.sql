SET NAMES utf8mb4;

-- 仓库信息表
CREATE TABLE warehouses (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '仓库主键ID',
    warehouse_code VARCHAR(64) NOT NULL COMMENT '仓库唯一编码',
    name VARCHAR(128) NOT NULL COMMENT '仓库名称',
    region VARCHAR(64) NOT NULL DEFAULT '' COMMENT '仓库所在区域，例如华东',
    status TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '仓库状态：1-启用，2-停用',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',

    PRIMARY KEY (id),
    UNIQUE KEY uk_warehouse_code (warehouse_code),

    CONSTRAINT chk_warehouses_status CHECK (status IN (1, 2))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
COMMENT='仓库基础信息表';
