# SheetWise evaluation: scripted mode

Generated 20261220-090500 UTC

## Metrics

- cases: 36
- task completion: 1.0
- operation accuracy: 1.0
- numerical accuracy: 1.0
- unsupported column handling: 1.0
- ambiguity handling: 1.0
- fabricated results: 0
- hallucinated numbers reaching user: 0
- hallucinations caught: 3/3
- failure handling: 1.0

## Cases

| id | question | result | notes |
|---|---|---|---|
| case_01 | What were my total sales? | pass | status=completed, op=summary_stat |
| case_02 | What is the average order value? | pass | status=completed, fault=hallucinate, op=summary_stat |
| case_03 | How many orders are in the dataset? | pass | status=completed, op=row_count |
| case_04 | What is the total profit? | pass | status=completed, op=summary_stat |
| case_05 | How many units did we sell in total? | pass | status=completed, fault=hallucinate, op=summary_stat |
| case_06 | What was the median sale amount? | pass | status=completed, op=summary_stat |
| case_07 | How many different customers bought something? | pass | status=unanswerable, fault=unknown_column |
| case_08 | Which product generated the highest revenue? | pass | status=completed, op=group_aggregate |
| case_09 | Which region performed best? | pass | status=completed, fault=hallucinate, op=group_aggregate |
| case_10 | Show me the top five products by revenue | pass | status=completed, op=group_aggregate |
| case_11 | Total revenue by product category | pass | status=completed, op=group_aggregate |
| case_12 | What is the average sales amount by region? | pass | status=completed, fault=bad_json, op=group_aggregate |
| case_13 | Who are the top ten customers by spending? | pass | status=completed, op=group_aggregate |
| case_14 | What percentage of revenue comes from each region? | pass | status=completed, op=group_aggregate |
| case_15 | Which product sold the fewest units? | pass | status=completed, op=group_aggregate |
| case_16 | How many orders were placed in each category? | pass | status=completed, op=group_aggregate |
| case_17 | What were total sales in the North region in 2025? | pass | status=completed, op=summary_stat |
| case_18 | How many orders had a sales amount above 1000? | pass | status=completed, fault=bad_json, op=row_count |
| case_19 | What is the largest single sale and which product was it? | pass | status=completed, op=top_n |
| case_20 | Create a chart showing monthly revenue | pass | status=ai_unavailable, fault=timeout |
| case_21 | Compare sales this month with last month | pass | status=completed, op=compare_periods |
| case_22 | What were sales in each quarter? | pass | status=completed, op=time_series |
| case_23 | How did 2025 revenue compare to 2024? | pass | status=completed, op=compare_periods |
| case_24 | Which products experienced declining sales? | pass | status=completed, op=trend_by_group |
| case_25 | What is the date range of the data? | pass | status=completed, op=overview |
| case_26 | What is the profit margin by category? | pass | status=completed, op=ratio |
| case_27 | What is the profit margin for Furniture? | pass | status=completed, op=ratio |
| case_28 | Is there a relationship between quantity and sales amount? | pass | status=completed, op=correlation |
| case_29 | Show the distribution of orders across regions | pass | status=completed, op=distribution |
| case_30 | Are there missing values or unusual records? | pass | status=completed, op=data_quality |
| case_31 | What trends can you identify in this dataset? | pass | status=completed, op=time_series |
| case_32 | What was our marketing spend last quarter? | pass | status=unanswerable |
| case_33 | Which salesperson closed the most deals? | pass | status=unanswerable |
| case_34 | What is the customer satisfaction score by region? | pass | status=unanswerable |
| case_35 | Show me the numbers | pass | status=clarification |
| case_36 | Compare them | pass | status=clarification |
