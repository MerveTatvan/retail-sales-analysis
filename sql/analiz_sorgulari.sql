-- Perakende satış analizi: SQL sorguları (DuckDB)
-- `sales` tablosu = data/processed/sales.parquet (mağaza × departman × hafta)
-- Her sorgu "-- name: <ad>" satırıyla başlar; src/retail/analysis.py bu adlarla çalıştırır.
-- Karşılaştırılabilir dönem: 2012 verisi Ekim sonunda bittiği için yıllar
-- ISO hafta 5–43 (Şubat başı – Ekim sonu) üzerinden kıyaslanır.

-- name: yearly_summary
-- S1: Yıllık toplam (karşılaştırılabilir haftalar) ve yıllık büyüme
WITH y AS (
    SELECT Year, SUM(Weekly_Sales) AS sales, COUNT(DISTINCT Date) AS weeks
    FROM sales
    WHERE Week BETWEEN 5 AND 43
    GROUP BY Year
)
SELECT Year,
       sales,
       weeks,
       sales / weeks AS avg_weekly_sales,
       sales / LAG(sales) OVER (ORDER BY Year) - 1 AS yoy_growth
FROM y
ORDER BY Year;

-- name: store_ranking
-- S2: Mağaza performansı: toplam, metrekare başına haftalık satış, 2011→2012 büyüme, oynaklık
WITH weekly AS (
    SELECT Store, Type, Size_m2, Date, Year, Week, SUM(Weekly_Sales) AS sales
    FROM sales
    GROUP BY ALL
),
growth AS (
    SELECT Store,
           SUM(CASE WHEN Year = 2011 THEN sales END) AS sales_2011,
           SUM(CASE WHEN Year = 2012 THEN sales END) AS sales_2012
    FROM weekly
    WHERE Week BETWEEN 5 AND 43
    GROUP BY Store
)
SELECT w.Store,
       w.Type,
       ROUND(MAX(w.Size_m2)) AS size_m2,
       SUM(w.sales) AS total_sales,
       AVG(w.sales) AS avg_weekly_sales,
       AVG(w.sales) / MAX(w.Size_m2) AS weekly_sales_per_m2,
       g.sales_2012 / g.sales_2011 - 1 AS growth_2011_2012,
       STDDEV_SAMP(w.sales) / AVG(w.sales) AS volatility_cv
FROM weekly w
JOIN growth g USING (Store)
GROUP BY w.Store, w.Type, g.sales_2011, g.sales_2012
ORDER BY total_sales DESC;

-- name: dept_ranking
-- S2: Departman performansı: toplam, 2011→2012 büyüme, kaç mağazada satıldığı, oynaklık
WITH weekly AS (
    SELECT Dept, Date, Year, Week, SUM(Weekly_Sales) AS sales, COUNT(DISTINCT Store) AS stores
    FROM sales
    GROUP BY ALL
)
SELECT Dept,
       SUM(sales) AS total_sales,
       MAX(stores) AS store_count,
       SUM(CASE WHEN Year = 2012 AND Week BETWEEN 5 AND 43 THEN sales END)
         / NULLIF(SUM(CASE WHEN Year = 2011 AND Week BETWEEN 5 AND 43 THEN sales END), 0) - 1
         AS growth_2011_2012,
       STDDEV_SAMP(sales) / NULLIF(AVG(sales), 0) AS volatility_cv
FROM weekly
GROUP BY Dept
ORDER BY total_sales DESC;

-- name: type_summary
-- S2: Mağaza tipi karşılaştırması
WITH store_week AS (
    SELECT Store, Type, Size_m2, Date, SUM(Weekly_Sales) AS sales
    FROM sales
    GROUP BY ALL
)
SELECT Type,
       COUNT(DISTINCT Store) AS stores,
       ROUND(AVG(Size_m2)) AS avg_size_m2,
       SUM(sales) AS total_sales,
       SUM(sales) / SUM(SUM(sales)) OVER () AS share_of_sales,
       AVG(sales) AS avg_weekly_sales_per_store,
       AVG(sales / Size_m2) AS weekly_sales_per_m2
FROM store_week
GROUP BY Type
ORDER BY Type;

-- name: dept_contribution
-- S3: Departman katkısı (Pareto): pay, kümülatif pay, ABC sınıfı
WITH d AS (
    SELECT Dept, SUM(Weekly_Sales) AS sales
    FROM sales
    GROUP BY Dept
),
ranked AS (
    SELECT Dept,
           sales,
           sales / SUM(sales) OVER () AS share,
           SUM(sales) OVER (ORDER BY sales DESC ROWS UNBOUNDED PRECEDING)
             / SUM(sales) OVER () AS cum_share,
           ROW_NUMBER() OVER (ORDER BY sales DESC) AS rank
    FROM d
)
SELECT *,
       CASE WHEN cum_share - share < 0.80 THEN 'A'
            WHEN cum_share - share < 0.95 THEN 'B'
            ELSE 'C' END AS abc_class
FROM ranked
ORDER BY rank;

-- name: dept_holiday_share
-- S3: Tatil haftalarında departman payı nasıl değişiyor?
WITH d AS (
    SELECT Dept,
           SUM(CASE WHEN Holiday <> '' THEN Weekly_Sales END) AS holiday_sales,
           SUM(CASE WHEN Holiday =  '' THEN Weekly_Sales END) AS normal_sales
    FROM sales
    GROUP BY Dept
)
SELECT Dept,
       holiday_sales / SUM(holiday_sales) OVER () AS holiday_share,
       normal_sales  / SUM(normal_sales)  OVER () AS normal_share,
       holiday_sales / SUM(holiday_sales) OVER ()
         - normal_sales / SUM(normal_sales) OVER () AS share_change
FROM d
ORDER BY share_change DESC;

-- name: store_week
-- S4: Mağaza × hafta seviyesinde satış ve dış etkenler
SELECT Store, Type, Date, Year, Month, Week, Holiday,
       SUM(Weekly_Sales)   AS sales,
       MAX(Temperature_C)  AS temperature_c,
       MAX(Fuel_Price)     AS fuel_price,
       MAX(CPI)            AS cpi,
       MAX(Unemployment)   AS unemployment,
       MAX(TotalMarkDown)  AS markdown,
       BOOL_OR(HasMarkDownData) AS has_markdown_data
FROM sales
GROUP BY ALL
ORDER BY Store, Date;
