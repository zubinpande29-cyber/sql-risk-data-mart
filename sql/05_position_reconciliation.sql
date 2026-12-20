WITH flows AS (
    SELECT trade_date,desk_id,symbol,SUM(quantity) AS traded_quantity
    FROM trades GROUP BY trade_date,desk_id,symbol
), inventory AS (
    SELECT *,LAG(quantity,1,0) OVER (PARTITION BY desk_id,symbol ORDER BY position_date) AS prior_quantity
    FROM positions
)
SELECT p.position_date,p.desk_id,p.symbol,p.quantity-p.prior_quantity-COALESCE(f.traded_quantity,0) AS quantity_break
FROM inventory p LEFT JOIN flows f ON f.trade_date=p.position_date AND f.desk_id=p.desk_id AND f.symbol=p.symbol
WHERE p.quantity-p.prior_quantity-COALESCE(f.traded_quantity,0)<>0
ORDER BY p.position_date,p.desk_id,p.symbol;
