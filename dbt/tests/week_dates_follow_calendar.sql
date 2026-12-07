-- Fails for any week whose dates do not follow week 1 (1989-09-14) in seven-day steps.
select week, week_start, week_end
from {{ ref('week_decode') }}
where week_start <> date '1989-09-14' + (week - 1) * 7
   or week_end <> week_start + 6

-- <> means not equal