SET NAMES utf8mb4;

-- 商品族信息表
CREATE TABLE product_family (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '商品族主键ID',
    name VARCHAR(128) NOT NULL COMMENT '商品族名称',
    category VARCHAR(64) NOT NULL COMMENT '商品族分类',
    short_description VARCHAR(500) NULL COMMENT '共享短描述',
    long_description VARCHAR(5000) NULL COMMENT '共享长描述',
    image_url VARCHAR(2048) NULL COMMENT '共享主图地址',
    attributes JSON NULL COMMENT '共享商品属性',
    content_quality VARCHAR(16) NULL COMMENT '商品内容质量等级，good、needs_work、poor，NULL 表示未评估',
    version BIGINT NOT NULL DEFAULT 1 COMMENT '商品资料版本号',
    gmt_create DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    gmt_modified DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后修改时间',

    PRIMARY KEY (id),
    KEY idx_name (name),
    KEY idx_category (category),
    CONSTRAINT chk_product_family_attributes
        CHECK (attributes IS NULL OR JSON_TYPE(attributes) = 'OBJECT'),
    CONSTRAINT chk_product_family_content_quality
        CHECK (content_quality IS NULL OR content_quality IN ('good', 'needs_work', 'poor'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
COMMENT='商品族共享信息表';

-- 可销售商品表，每行对应一个 SKU
CREATE TABLE product (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '商品主键ID',
    family_id BIGINT UNSIGNED NOT NULL COMMENT '所属商品族ID',
    sku_code VARCHAR(64) NOT NULL COMMENT 'SKU唯一编码',
    name VARCHAR(128) NOT NULL COMMENT '商品名称',
    unit VARCHAR(16) NOT NULL COMMENT '商品计量单位，例如件、箱、台',
    unit_cost DECIMAL(12, 2) UNSIGNED NOT NULL DEFAULT 0.00 COMMENT '商品单位基础采购成本',
    price DECIMAL(12, 2) UNSIGNED NULL COMMENT '售价，空值表示待录入',
    image_url VARCHAR(2048) NULL COMMENT '主图地址',
    attributes JSON NULL COMMENT '商品属性',
    option_values JSON NULL COMMENT '规格键值，例如颜色和尺码',
    is_enabled TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '是否启用，1启用，0停用',
    gmt_create DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    gmt_modified DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后修改时间',

    PRIMARY KEY (id),
    UNIQUE KEY uk_sku_code (sku_code),
    KEY idx_name (name),
    KEY idx_family_id (family_id),

    CONSTRAINT chk_product_attributes
        CHECK (attributes IS NULL OR JSON_TYPE(attributes) = 'OBJECT'),
    CONSTRAINT chk_product_option_values
        CHECK (option_values IS NULL OR JSON_TYPE(option_values) = 'OBJECT'),
    CONSTRAINT chk_product_is_enabled CHECK (is_enabled IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
COMMENT='商品基础信息表';
