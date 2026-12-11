-- One row per category, store and week: sales, gross profit and coded-promotion totals for the dashboard.
with weekly as (
    select
        category,
        store,
        week,
        count(*) as item_rows,
        sum(units_sold) as units_sold,
        sum(sales_dollars) as sales_dollars,
        sum(case when gross_margin_pct is not null then sales_dollars else 0 end)
            as sales_with_margin_dollars,
        sum(coalesce(sales_dollars * gross_margin_pct / 100, 0)) as gross_profit_dollars,
        sum(case when promo_code is not null then sales_dollars else 0 end)
            as promo_sales_dollars,
        sum(case when promo_code is not null and gross_margin_pct is not null
                then sales_dollars else 0 end) as promo_sales_with_margin_dollars,
        sum(case when promo_code is not null
                then coalesce(sales_dollars * gross_margin_pct / 100, 0) else 0 end)
            as promo_gross_profit_dollars
    from {{ ref('stg_dominicks__movement') }}
    group by category, store, week
)

select
    w.category,
    w.store,
    w.week,
    d.week_start,
    d.event,
    w.item_rows,
    w.units_sold,
    w.sales_dollars,
    w.sales_with_margin_dollars,
    w.gross_profit_dollars,
    w.promo_sales_dollars,
    w.promo_sales_with_margin_dollars,
    w.promo_gross_profit_dollars
from weekly as w
left join {{ ref('week_decode') }} as d on w.week = d.week
