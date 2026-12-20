SELECT p.position_date AS report_date,p.desk_id,
       SUM(p.quantity*px.close) AS net_exposure,
       SUM(ABS(p.quantity*px.close)) AS gross_exposure,
       SUM(CASE WHEN p.quantity>0 THEN p.quantity*px.close ELSE 0 END) AS long_exposure,
       SUM(CASE WHEN p.quantity<0 THEN -p.quantity*px.close ELSE 0 END) AS short_exposure
FROM positions p JOIN prices px ON px.price_date=p.position_date AND px.symbol=p.symbol
GROUP BY p.position_date,p.desk_id ORDER BY report_date,p.desk_id;
