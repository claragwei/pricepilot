-- Fails for any where no data exists for a week in the week_decode table, except known gaps 219 and 400.
-- CTE : subquery moved to the top and given a name
with weeks_with_sales as (          -- give the subquery a name, up top
    select distinct week
    from {{ ref('stg_dominicks__movement') }}
)

select w.week, w.week_start
from {{ ref('week_decode') }} w
left join weeks_with_sales m on w.week = m.week     -- use it by name, like a table
where m.week is null  
and w.week not in (219, 400)   -- known gaps: 219 has no data in any category; 400 is after the data ends (week 399)