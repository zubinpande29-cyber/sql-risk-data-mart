PRAGMA foreign_keys = ON;
CREATE TABLE desks (desk_id TEXT PRIMARY KEY);
CREATE TABLE instruments (
    symbol TEXT PRIMARY KEY, asset_class TEXT NOT NULL, currency TEXT NOT NULL CHECK(currency='USD')
);
CREATE TABLE prices (
    price_date TEXT NOT NULL, symbol TEXT NOT NULL REFERENCES instruments(symbol),
    close REAL NOT NULL CHECK(close>0), PRIMARY KEY(price_date,symbol)
);
CREATE TABLE trades (
    trade_id INTEGER PRIMARY KEY, trade_date TEXT NOT NULL,
    desk_id TEXT NOT NULL REFERENCES desks(desk_id), symbol TEXT NOT NULL REFERENCES instruments(symbol),
    quantity INTEGER NOT NULL CHECK(quantity<>0), execution_price REAL NOT NULL CHECK(execution_price>0),
    fee REAL NOT NULL CHECK(fee>=0), FOREIGN KEY(trade_date,symbol) REFERENCES prices(price_date,symbol)
);
CREATE TABLE positions (
    position_date TEXT NOT NULL, desk_id TEXT NOT NULL REFERENCES desks(desk_id),
    symbol TEXT NOT NULL REFERENCES instruments(symbol), quantity INTEGER NOT NULL,
    PRIMARY KEY(position_date,desk_id,symbol),
    FOREIGN KEY(position_date,symbol) REFERENCES prices(price_date,symbol)
);
CREATE INDEX trades_by_date_desk_symbol ON trades(trade_date,desk_id,symbol);
CREATE VIEW daily_desk_pnl AS
WITH marks AS (
    SELECT p.*, px.close,
           LAG(p.quantity,1,0) OVER (PARTITION BY p.desk_id,p.symbol ORDER BY p.position_date) AS prior_quantity,
           LAG(px.close,1,px.close) OVER (PARTITION BY p.desk_id,p.symbol ORDER BY p.position_date) AS prior_close
    FROM positions p JOIN prices px ON px.price_date=p.position_date AND px.symbol=p.symbol
), flows AS (
    SELECT trade_date,desk_id,symbol,
           SUM(quantity*execution_price) AS cost, SUM(quantity) AS traded_quantity, SUM(fee) AS fees
    FROM trades GROUP BY trade_date,desk_id,symbol
)
SELECT m.position_date AS report_date,m.desk_id,
       SUM(m.prior_quantity*(m.close-m.prior_close)) AS holding_pnl,
       SUM(COALESCE(f.traded_quantity,0)*m.close-COALESCE(f.cost,0)) AS execution_pnl,
       SUM(COALESCE(f.fees,0)) AS fees,
       SUM(m.prior_quantity*(m.close-m.prior_close)
           +COALESCE(f.traded_quantity,0)*m.close-COALESCE(f.cost,0)-COALESCE(f.fees,0)) AS net_pnl
FROM marks m LEFT JOIN flows f ON f.trade_date=m.position_date AND f.desk_id=m.desk_id AND f.symbol=m.symbol
GROUP BY m.position_date,m.desk_id;
