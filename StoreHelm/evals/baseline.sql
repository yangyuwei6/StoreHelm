-- 仅用于开发库。独立于 Go 服务计算固定题目的预期值。
START TRANSACTION READ ONLY;

WITH shipped AS (
    SELECT o.id, DATE(o.shipped_at) AS day, d.product_id, d.family_id,
           d.quantity AS qty, d.unit_price * d.quantity AS revenue
    FROM sales_orders o JOIN sales_order_details d ON d.order_id = o.id
    WHERE o.status = 'shipped' AND o.shipped_at >= '2026-11-17' AND o.shipped_at < '2026-12-17'
), week_sales AS (
    SELECT * FROM shipped WHERE day BETWEEN '2026-12-07' AND '2026-12-13'
), ranking AS (
    SELECT family_id, SUM(qty) AS units FROM week_sales
    GROUP BY family_id ORDER BY units DESC, family_id LIMIT 5
), stock AS (
    SELECT p.id, p.family_id, i.on_hand_qty AS balance, p.is_enabled,
           COALESCE(SUM(s.qty), 0) AS sold
    FROM inventories i JOIN warehouses w ON w.id = i.warehouse_id
    JOIN product p ON p.id = i.product_id
    LEFT JOIN shipped s ON s.product_id = p.id
    WHERE w.status = 1
    GROUP BY p.id, p.family_id, i.on_hand_qty, p.is_enabled
)
SELECT 'sales-01', JSON_ARRAY(SUM(revenue), COUNT(DISTINCT id), SUM(qty)) FROM week_sales
UNION ALL SELECT 'sales-03', JSON_ARRAY(MAX(IF(family_id=55,units,NULL)), MAX(IF(family_id=47,units,NULL))) FROM ranking
UNION ALL SELECT 'sales-04', JSON_ARRAY(SUM(revenue),SUM(qty)) FROM week_sales WHERE family_id=47
UNION ALL SELECT 'sales-05', JSON_OBJECTAGG(product_id,units) FROM (
    SELECT product_id,SUM(qty) AS units FROM shipped WHERE product_id IN (68,69,70) GROUP BY product_id
) sku_sales
UNION ALL SELECT 'sales-06', JSON_ARRAY(SUM(revenue),300000-SUM(revenue)) FROM shipped WHERE day >= '2026-12-01'
UNION ALL SELECT 'sales-07', JSON_ARRAY(prior_amount,current_amount,prior_amount-current_amount) FROM (
    SELECT SUM(IF(day BETWEEN '2026-12-07' AND '2026-12-09',revenue,0)) AS prior_amount,
           SUM(IF(day >= '2026-12-14',revenue,0)) AS current_amount FROM shipped
) comparison
UNION ALL SELECT 'inventory-03', JSON_OBJECTAGG(id,balance) FROM stock WHERE balance=0
UNION ALL SELECT 'inventory-04', JSON_OBJECTAGG(id,balance) FROM stock
    WHERE is_enabled=1 AND balance>0 AND sold=0
UNION ALL SELECT 'inventory-05', JSON_OBJECTAGG(id,balance) FROM stock
    WHERE is_enabled=1 AND balance>0 AND balance*30 <= sold*7
UNION ALL SELECT 'cross_module-01', JSON_ARRAY(id,balance) FROM stock WHERE id=63
UNION ALL SELECT 'cross_module-03', JSON_OBJECTAGG(id,CEIL(sold*14/30-balance)) FROM stock
    WHERE is_enabled=1 AND family_id IN (SELECT family_id FROM ranking) AND sold*14>balance*30
UNION ALL SELECT 'cross_module-04', JSON_ARRAY(SUM(revenue)) FROM week_sales;

ROLLBACK;
