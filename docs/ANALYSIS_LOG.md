# Analysis log

Running record of the business questions, the evidence for each, and what follows from it.

## Big question
**Which categories and promotions drive gross profit, not just sales, and where should Dominick's keep, cut, or retest discounts?**

- **Audience:** a category manager who sets promotions.
- **Data:** Dominick's weekly scanner data, 28 categories, 93 stores, 1989–1997.
- **Claim limit:** the data is observational, so findings are associations, not causes.

KPI formulas are in the [README](../README.md#business-kpis).

## Small questions

| ID | Question | KPIs | Slice by | Status |
|---|---|---|---|---|
| **Trends** | | | | |
| Q1 | How have sales, gross profit, units, and margin changed over time? | Sales $, gross profit $, gross margin % | Year, month | Open |
| Q2 | Are some months or holiday weeks consistently high or low? | Sales $, gross profit $ | Month, week, holiday | Open |
| Q3 | Which categories grew or shrank year over year? | Sales growth YoY | Category, year | Open |
| **Segmentation** | | | | |
| Q4 | Which categories and stores earn the sales, and which earn the profit? | Sales $, gross profit $, gross margin % | Category, store | Open |
| Q5 | How much of gross profit comes from the top 20% of categories? | Profit concentration | Category, year | Open |
| Q6 | Do sales per customer differ between stores and over time? | Sales per customer | Store, store tier, week | Open |
| **Promotions** | | | | |
| Q7 | How much of sales happens on promotion, and is that share rising? | Promo share of sales | Category, year, promo type | Open |
| Q8 | How many extra units go with a promotion week? | Promo lift | Category, promo type | Open |
| Q9 | Which categories' promotions go with higher gross profit, and which with lower? | Promo net profit | Category, promo type, store tier | Open |
| **Root cause** | | | | |
| Q10 | What explains the largest spikes, dips, and outliers found above? | The KPI that moved | One more dimension at a time | Open |

## Findings
One entry per answered question. Nothing is recorded until a query has produced it.

| Date | ID | Query | Finding | So what for the category manager | Follow-up |
|---|---|---|---|---|---|

## Definitions to settle before querying (proposed, not yet decided)
- **Promotion week:** two versions, reported side by side. (a) The row has a `promo_code`. (b) The item's price in that store is at least 10% below its recent median price.
- **Normal week baseline:** the median non-promotion week of the same item in the same store.
- **Year comparisons:** week 1 starts 1989-09-14 and there are 399 weeks, so only 1990–1996 are full calendar years.

## Data cautions
- Gross profit covers only rows with a valid margin; report that coverage beside the number.
- Promotion codes are incomplete, and some codes are undocumented.
- Week 219 has no data in any category, and single categories have more gaps, so check coverage before comparing periods.
- Week numbers are not yet mapped to dates in the warehouse; Q1 to Q3 need that first.
- Details and counts are in the [data dictionary](DATA_DICTIONARY.md).
