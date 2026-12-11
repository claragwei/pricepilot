-- Fails for any category where the mart's rows or sales differ from the clean staging table.
with staged as (
    select category, count(*) as n, sum(sales_dollars) as sales
    from {{ ref('stg_dominicks__movement') }}
    group by category
),
mart as (
    select category, sum(item_rows) as n, sum(sales_dollars) as sales
    from {{ ref('mart_category_store_week') }}
    group by category
)

select s.category, s.n as staged_rows, m.n as mart_rows, s.sales as staged_sales, m.sales as mart_sales
from staged s
left join mart m using (category)
where m.category is null or s.n <> m.n or abs(s.sales - m.sales) > 1
