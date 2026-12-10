# Cereal: first look in SQL

Exploratory queries on the raw Dominick's cereal data (`pricepilot.raw` on Snowflake). The runnable file is [01_cereal_eda.sql](../../sql/eda/01_cereal_eda.sql).

The results below come from running the same queries on the local raw files with DuckDB. `profit` is a gross margin percent, and `price` is for a bundle of `qty` units.

## 1. How big is the data?

```sql
SELECT COUNT(*) AS n_rows,
       COUNT(DISTINCT store) AS stores,
       COUNT(DISTINCT upc) AS products,
       MIN(week) AS first_week,
       MAX(week) AS last_week
FROM wcer;
```

| rows | stores | products | first week | last week |
|---|---|---|---|---|
| 6,602,582 | 93 | 490 | 1 | 399 |

## 2. How much of the data is usable?

```sql
SELECT CASE
           WHEN store IS NULL OR week IS NULL OR ok IS NULL THEN 'incomplete_row'
           WHEN ok = 0 THEN 'ok_flag_zero'
           WHEN price IS NULL OR price <= 0 OR move IS NULL OR move <= 0 THEN 'no_sale_recorded'
           ELSE 'kept'
       END AS status,
       COUNT(*) AS n_rows,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_rows
FROM wcer
GROUP BY 1
ORDER BY n_rows DESC;
```

| status | rows | % of rows |
|---|---|---|
| kept | 4,707,776 | 71.3 |
| no_sale_recorded | 1,753,521 | 26.6 |
| ok_flag_zero | 141,285 | 2.1 |

## 3. How do weekly sales and gross profit move?
- Sales: defined in the data dictionary as: "the price of a bundle of QTY units." - price × units ÷ bundle size
- Gross Profit: defined in the data dictionary as: "the gross margin in percent that DFF makes on the sale of the UPC." - sales dollars × margin% ÷ 100


- move = # units sold
- price = retail price
- profit = gross margin
- qty = number of items bundled together

```sql
SELECT week,
       ROUND(SUM(price * move / qty)) AS sales_dollars,
       ROUND(SUM(price * move / qty * profit / 100)) AS gross_profit_dollars
FROM wcer
WHERE ok = 1 AND price > 0 AND move > 0
GROUP BY week
ORDER BY week;
```

366 weeks have sales.

![Weekly cereal sales and gross profit](cereal_weekly_sales.png)

- Gross profit is negative in 11 scattered weeks between weeks 184 and 232, and in week 261. There is no data for weeks 284–309, with shorter gaps elsewhere.

## 4. Which products sell the most?

```sql
SELECT u.descrip,
       u.size,
       ROUND(SUM(m.price * m.move / m.qty)) AS sales_dollars,
       ROUND(100 * SUM(m.price * m.move / m.qty * m.profit / 100)
             / SUM(m.price * m.move / m.qty), 1) AS gross_margin_pct
FROM wcer AS m
JOIN upccer AS u ON m.upc = u.upc
WHERE m.ok = 1 AND m.price > 0 AND m.move > 0
GROUP BY u.upc, u.descrip, u.size
ORDER BY sales_dollars DESC
LIMIT 10;
```

| rank | product | size | sales $ | gross margin % |
|---:|---|---|---:|---:|
| 1 | CHEERIOS | 15 OZ | 5,715,981 | 12.6 |
| 2 | HONEY NUT CHEERIOS | 14 OZ | 4,154,656 | 12.3 |
| 3 | KELLOGG'S FROSTED FL | 20 OZ | 3,931,466 | 7.7 |
| 4 | KELLOGGS FRUIT LOOPS | 15 OZ | 3,589,031 | 14.0 |
| 5 | KELLOGGS CORN FLAKES | 18 OZ | 3,488,292 | 12.2 |
| 6 | CHEERIOS | 10 OZ | 3,464,035 | 11.9 |
| 7 | KELLOGG'S FROSTED FL | 15 OZ | 3,326,670 | 12.3 |
| 8 | KELLOGGS SPECIAL K | 18 OZ | 3,143,529 | 14.8 |
| 9 | KELLOGGS CORN POPS | 15 OZ | 3,132,157 | 9.6 |
| 10 | KELLOGGS SPECIAL K | 12 OZ | 3,120,524 | 15.7 |


- Cheerios 15 oz sells the most, about $5.7M, roughly $1.6M ahead of second place.
- Best sellers aren't the most profitable per dollar. Kellogg's Frosted Flakes 20 oz is third in sales but has the lowest margin on the list, 7.7%.

## 5. How do promotion rows compare?
- pct of sales: Group sales ÷ all sales
- gross margin pct: Group profit ÷ group sales

```sql
SELECT CASE WHEN TRIM(COALESCE(sale, '')) <> '' THEN 'promo' ELSE 'no_promo_code' END AS promo,
       ROUND(SUM(price * move / qty)) AS sales_dollars,
       ROUND(100 * SUM(price * move / qty) / SUM(SUM(price * move / qty)) OVER (), 1)
           AS pct_of_sales,
       ROUND(100 * SUM(price * move / qty * profit / 100) / SUM(price * move / qty), 1)
           AS gross_margin_pct
FROM wcer
WHERE ok = 1 AND price > 0 AND move > 0
GROUP BY 1
ORDER BY sales_dollars DESC;
```

| rows | sales $ | % of sales | gross margin % |
|---|---:|---:|---:|
| no promo code | 216,112,910 | 82.5 | 16.6 |
| promo | 45,895,673 | 17.5 | 9.0 |


