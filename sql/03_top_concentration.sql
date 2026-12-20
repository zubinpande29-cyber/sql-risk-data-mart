WITH exposure AS (
    SELECT p.position_date AS report_date,p.desk_id,p.symbol,ABS(p.quantity*px.close) AS gross_value
    FROM positions p JOIN prices px ON px.price_date=p.position_date AND px.symbol=p.symbol
), ranked AS (
    SELECT *,ROW_NUMBER() OVER (PARTITION BY report_date,desk_id ORDER BY gross_value DESC,symbol) AS exposure_rank,
           gross_value/NULLIF(SUM(gross_value) OVER (PARTITION BY report_date,desk_id),0) AS gross_weight
    FROM exposure
)
SELECT *,SUM(gross_weight) OVER (PARTITION BY report_date,desk_id ORDER BY exposure_rank ROWS UNBOUNDED PRECEDING) AS cumulative_weight
FROM ranked WHERE exposure_rank<=:top_n ORDER BY report_date,desk_id,exposure_rank;
