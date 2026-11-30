-- Queries run by src/analyse.py against the SQLite table: prices(date, commodity, price)
-- date is the first day of each month (YYYY-MM-DD); price is the monthly average in USD.

-- name: monthly_returns
-- Month-on-month % change for every commodity, using a window function.
WITH lagged AS (
    SELECT date,
           commodity,
           price,
           LAG(price) OVER (PARTITION BY commodity ORDER BY date) AS prev_price
    FROM prices
)
SELECT date,
       commodity,
       ROUND(price, 2) AS price,
       ROUND((price / prev_price - 1) * 100, 2) AS return_pct
FROM lagged
WHERE prev_price IS NOT NULL
ORDER BY commodity, date;

-- name: yearly_summary
-- Average, low, high and number of months per commodity per year.
SELECT commodity,
       SUBSTR(date, 1, 4) AS year,
       ROUND(AVG(price), 2) AS avg_price,
       ROUND(MIN(price), 2) AS min_price,
       ROUND(MAX(price), 2) AS max_price,
       COUNT(*) AS months
FROM prices
GROUP BY commodity, SUBSTR(date, 1, 4)
ORDER BY commodity, year;

-- name: biggest_moves
-- The 3 largest monthly rises and falls per commodity (by absolute % change).
WITH lagged AS (
    SELECT date,
           commodity,
           price,
           LAG(price) OVER (PARTITION BY commodity ORDER BY date) AS prev_price
    FROM prices
),
returns AS (
    SELECT date,
           commodity,
           (price / prev_price - 1) * 100 AS return_pct
    FROM lagged
    WHERE prev_price IS NOT NULL
),
ranked AS (
    SELECT date,
           commodity,
           return_pct,
           RANK() OVER (PARTITION BY commodity ORDER BY ABS(return_pct) DESC) AS move_rank
    FROM returns
)
SELECT commodity,
       date,
       ROUND(return_pct, 2) AS return_pct,
       move_rank
FROM ranked
WHERE move_rank <= 3
ORDER BY commodity, move_rank;

-- name: latest_vs_5yr_avg
-- How the latest price compares with the average of the previous 60 months.
WITH latest AS (
    SELECT commodity, MAX(date) AS last_date FROM prices GROUP BY commodity
)
SELECT p.commodity,
       l.last_date,
       ROUND(p.price, 2) AS latest_price,
       ROUND((SELECT AVG(p2.price)
              FROM prices p2
              WHERE p2.commodity = p.commodity
                AND p2.date < l.last_date
                AND p2.date >= DATE(l.last_date, '-60 months')), 2) AS avg_prev_60m,
       ROUND((p.price / (SELECT AVG(p2.price)
                         FROM prices p2
                         WHERE p2.commodity = p.commodity
                           AND p2.date < l.last_date
                           AND p2.date >= DATE(l.last_date, '-60 months')) - 1) * 100, 1) AS pct_vs_avg
FROM prices p
JOIN latest l ON l.commodity = p.commodity AND l.last_date = p.date
ORDER BY pct_vs_avg DESC;
