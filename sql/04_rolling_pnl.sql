SELECT report_date,desk_id,net_pnl,
       SUM(net_pnl) OVER (PARTITION BY desk_id ORDER BY report_date ROWS UNBOUNDED PRECEDING) AS cumulative_pnl,
       SUM(net_pnl) OVER (PARTITION BY desk_id ORDER BY report_date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW) AS rolling_20_session_pnl
FROM daily_desk_pnl ORDER BY report_date,desk_id;
