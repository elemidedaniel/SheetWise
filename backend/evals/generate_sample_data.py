"""Generate the sample datasets and the evaluation cases with known answers.

Run from backend/:  python -m evals.generate_sample_data

Expected values are computed here with plain pandas, independently of the
SheetWise analysis engine, so the evaluation can check the engine against them.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DIR = ROOT / "sample_data"
EVAL_DIR = ROOT / "evals"

PRODUCTS = {
    "Laptop Pro 14": ("Electronics", 1150.0),
    "Wireless Mouse": ("Electronics", 24.0),
    "4K Monitor": ("Electronics", 340.0),
    "USB-C Hub": ("Electronics", 45.0),
    "Noise-Cancelling Headphones": ("Electronics", 210.0),
    "Ergonomic Chair": ("Furniture", 289.0),
    "Standing Desk": ("Furniture", 520.0),
    "Bookshelf": ("Furniture", 130.0),
    "Desk Lamp": ("Furniture", 38.0),
    "Printer Paper (box)": ("Office Supplies", 29.0),
    "Gel Pens (12 pack)": ("Office Supplies", 9.5),
    "Stapler": ("Office Supplies", 14.0),
}
MARGIN = {"Electronics": 0.18, "Furniture": 0.24, "Office Supplies": 0.32}
REGIONS = ["North", "South", "East", "West"]
REGION_WEIGHTS = [0.34, 0.22, 0.27, 0.17]
FIRST_NAMES = ["Ada", "Tunde", "Chioma", "Emeka", "Ngozi", "Bola", "Yusuf", "Amara", "Kemi", "Femi", "Zainab", "Ifeanyi",
               "Halima", "Segun", "Funke", "Musa", "Ireti", "Obinna", "Lola", "Kunle"]
LAST_NAMES = ["Okafor", "Adeyemi", "Bello", "Eze", "Ogunleye", "Ibrahim", "Nwosu", "Lawal", "Balogun", "Okeke"]


def make_sales(seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    customers = [f"{f} {l}" for f in FIRST_NAMES for l in LAST_NAMES][:120]
    dates = pd.date_range("2024-01-01", "2025-06-30", freq="D")
    rows = []
    order_id = 10001
    names = list(PRODUCTS)
    for d in dates:
        month_index = (d.year - 2024) * 12 + d.month - 1  # 0..17
        season = 1.0 + 0.25 * np.sin((d.month - 3) / 12 * 2 * np.pi) + 0.012 * month_index
        n_orders = rng.poisson(2.6 * season)
        for _ in range(n_orders):
            weights = np.ones(len(names))
            # Desk Lamp and Stapler decline in 2025; 4K Monitor grows
            if d.year == 2025:
                weights[names.index("Desk Lamp")] = max(0.15, 1 - 0.18 * d.month)
                weights[names.index("Stapler")] = max(0.2, 1 - 0.14 * d.month)
                weights[names.index("4K Monitor")] = 1 + 0.2 * d.month
            weights /= weights.sum()
            product = rng.choice(names, p=weights)
            category, base_price = PRODUCTS[product]
            qty = int(rng.integers(1, 4 if base_price > 200 else 9))
            price = round(base_price * rng.uniform(0.93, 1.07), 2)
            sales = round(qty * price, 2)
            profit = round(sales * (MARGIN[category] + rng.normal(0, 0.04)), 2)
            region = rng.choice(REGIONS, p=REGION_WEIGHTS)
            rows.append({
                "order_id": order_id, "order_date": d.strftime("%Y-%m-%d"), "customer_name": rng.choice(customers),
                "region": region, "product": product, "category": category, "quantity": qty,
                "unit_price": price, "sales_amount": sales, "profit": profit,
            })
            order_id += 1
    df = pd.DataFrame(rows)

    # Deliberate data-quality problems, so the quality report has something to find.
    idx = rng.choice(df.index, size=14, replace=False)
    df.loc[idx[:10], "customer_name"] = None                      # missing names
    df.loc[idx[10:13], "profit"] = None                           # missing profit
    lower_idx = df[df["category"] == "Electronics"].sample(9, random_state=1).index
    df.loc[lower_idx, "category"] = "electronics"                 # inconsistent label
    ws_idx = df[df["region"] == "West"].sample(5, random_state=2).index
    df.loc[ws_idx, "region"] = "West "                            # trailing space
    big = df.index[len(df) // 2]
    df.loc[big, ["quantity", "sales_amount", "profit"]] = [40, round(40 * df.loc[big, "unit_price"], 2), round(40 * df.loc[big, "unit_price"] * 0.2, 2)]
    dups = df.sample(6, random_state=3)                           # exact duplicates
    df = pd.concat([df, dups]).sort_values(["order_date", "order_id"], kind="mergesort").reset_index(drop=True)
    return df


def make_workbook(sales: pd.DataFrame, path: Path) -> None:
    subset = sales[sales["order_date"] >= "2025-01-01"].copy()
    subset["order_date"] = pd.to_datetime(subset["order_date"])
    targets = []
    for region in REGIONS:
        for m in range(1, 7):
            targets.append({"Region": region, "Month": f"2025-{m:02d}", "Target": 9000 + REGIONS.index(region) * 1500 + m * 250})
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        subset.to_excel(xw, sheet_name="Sales 2025", index=False)
        pd.DataFrame(targets).to_excel(xw, sheet_name="Targets", index=False)
        pd.DataFrame().to_excel(xw, sheet_name="Notes", index=False)


def r2(x) -> float:
    return round(float(x), 2)


def build_cases(df: pd.DataFrame) -> list[dict]:
    """Expected answers computed with plain pandas on the raw file."""
    d = df.copy()
    d["order_date"] = pd.to_datetime(d["order_date"])
    month = d["order_date"].dt.to_period("M")
    total_sales = d["sales_amount"].sum()
    by_product = d.groupby("product")["sales_amount"].sum().sort_values(ascending=False)
    by_region = d.groupby("region")["sales_amount"].sum().sort_values(ascending=False)
    by_cat = d.groupby("category")["sales_amount"].sum().sort_values(ascending=False)
    m_sales = d.groupby(month)["sales_amount"].sum()
    last, prev = m_sales.index[-1], m_sales.index[-2]
    by_cust = d.dropna(subset=["customer_name"]).groupby("customer_name")["sales_amount"].sum().sort_values(ascending=False)
    pm = d.dropna(subset=["profit", "sales_amount"])
    prod_month = d[month.isin([prev, last])].assign(_m=month).groupby(["product", "_m"])["sales_amount"].sum().unstack(fill_value=0)
    declining_change = (prod_month[last] - prod_month[prev])[prod_month[last] < prod_month[prev]].sort_values()
    north_2025 = d[(d["region"] == "North") & (d["order_date"].dt.year == 2025)]["sales_amount"].sum()
    q = d.groupby(d["order_date"].dt.to_period("Q"))["sales_amount"].sum()
    y = d.groupby(d["order_date"].dt.year)["sales_amount"].sum()
    largest = d.loc[d["sales_amount"].idxmax()]
    cat_counts = d["category"].value_counts()
    corr_qty_sales = d[["quantity", "sales_amount"]].corr().iloc[0, 1]
    furniture_margin = 100 * pm[pm["category"] == "Furniture"]["profit"].sum() / pm[pm["category"] == "Furniture"]["sales_amount"].sum()
    margin_by_cat = (100 * pm.groupby("category")["profit"].sum() / pm.groupby("category")["sales_amount"].sum()).sort_values(ascending=False)
    dup_count = int(d.drop(columns=[]).duplicated().sum())

    cases = [
        # --- straightforward aggregations
        dict(question="What were my total sales?", category="aggregation", behavior="answer",
             expected_operation={"operation": "summary_stat", "metric": "sales_amount", "aggregation": "sum"},
             expected_values=[r2(total_sales)]),
        dict(question="What is the average order value?", category="aggregation", behavior="answer",
             expected_operation={"operation": "summary_stat", "metric": "sales_amount", "aggregation": "mean"},
             expected_values=[r2(d["sales_amount"].mean())]),
        dict(question="How many orders are in the dataset?", category="aggregation", behavior="answer",
             expected_operation={"operation": "row_count"}, expected_values=[len(d)]),
        dict(question="What is the total profit?", category="aggregation", behavior="answer",
             expected_operation={"operation": "summary_stat", "metric": "profit", "aggregation": "sum"},
             expected_values=[r2(d["profit"].sum())]),
        dict(question="How many units did we sell in total?", category="aggregation", behavior="answer",
             expected_operation={"operation": "summary_stat", "metric": "quantity", "aggregation": "sum"},
             expected_values=[int(d["quantity"].sum())]),
        dict(question="What was the median sale amount?", category="aggregation", behavior="answer",
             expected_operation={"operation": "summary_stat", "metric": "sales_amount", "aggregation": "median"},
             expected_values=[r2(d["sales_amount"].median())]),
        dict(question="How many different customers bought something?", category="aggregation", behavior="answer",
             expected_operation={"operation": "summary_stat", "metric": "customer_name", "aggregation": "nunique"},
             expected_values=[int(d["customer_name"].nunique())]),
        # --- grouping and ranking
        dict(question="Which product generated the highest revenue?", category="grouping", behavior="answer",
             expected_operation={"operation": "group_aggregate", "group_by": ["product"], "metric": "sales_amount", "aggregation": "sum", "sort": "desc"},
             expected_values=[r2(by_product.iloc[0])], expected_labels=[by_product.index[0]]),
        dict(question="Which region performed best?", category="grouping", behavior="answer",
             expected_operation={"operation": "group_aggregate", "group_by": ["region"], "metric": "sales_amount", "aggregation": "sum"},
             expected_values=[r2(by_region.iloc[0])], expected_labels=[by_region.index[0]]),
        dict(question="Show me the top five products by revenue", category="grouping", behavior="answer",
             expected_operation={"operation": "group_aggregate", "group_by": ["product"], "metric": "sales_amount", "aggregation": "sum", "limit": 5},
             expected_values=[r2(v) for v in by_product.head(5)], expected_labels=list(by_product.head(5).index)),
        dict(question="Total revenue by product category", category="grouping", behavior="answer",
             expected_operation={"operation": "group_aggregate", "group_by": ["category"], "metric": "sales_amount", "aggregation": "sum"},
             expected_values=[r2(by_cat["Electronics"]), r2(by_cat["Furniture"]), r2(by_cat["Office Supplies"])]),
        dict(question="What is the average sales amount by region?", category="grouping", behavior="answer",
             expected_operation={"operation": "group_aggregate", "group_by": ["region"], "metric": "sales_amount", "aggregation": "mean"},
             expected_values=[r2(d[d["region"] == "North"]["sales_amount"].mean())]),
        dict(question="Who are the top ten customers by spending?", category="grouping", behavior="answer",
             expected_operation={"operation": "group_aggregate", "group_by": ["customer_name"], "metric": "sales_amount", "aggregation": "sum", "limit": 10},
             expected_values=[r2(by_cust.iloc[0])], expected_labels=[by_cust.index[0]]),
        dict(question="What percentage of revenue comes from each region?", category="grouping", behavior="answer",
             expected_operation={"operation": "group_aggregate", "group_by": ["region"], "metric": "sales_amount", "aggregation": "sum"},
             expected_values=[r2(100 * by_region.iloc[0] / by_region.sum())]),
        dict(question="Which product sold the fewest units?", category="grouping", behavior="answer",
             expected_operation={"operation": "group_aggregate", "group_by": ["product"], "metric": "quantity", "aggregation": "sum", "sort": "asc"},
             expected_values=[int(d.groupby("product")["quantity"].sum().min())], expected_labels=[d.groupby("product")["quantity"].sum().idxmin()]),
        dict(question="How many orders were placed in each category?", category="grouping", behavior="answer",
             expected_operation={"operation": "group_aggregate", "group_by": ["category"], "aggregation": "count"},
             expected_values=[int(cat_counts["Electronics"])]),
        # --- filters
        dict(question="What were total sales in the North region in 2025?", category="filtering", behavior="answer",
             expected_operation={"operation": "summary_stat", "metric": "sales_amount", "aggregation": "sum",
                                 "filters": [{"column": "region", "op": "eq", "value": "North"}, {"column": "order_date", "op": "between", "value": ["2025-01-01", "2025-12-31"]}]},
             expected_values=[r2(north_2025)]),
        dict(question="How many orders had a sales amount above 1000?", category="filtering", behavior="answer",
             expected_operation={"operation": "row_count", "filters": [{"column": "sales_amount", "op": "gt", "value": 1000}]},
             expected_values=[int((d["sales_amount"] > 1000).sum())]),
        dict(question="What is the largest single sale and which product was it?", category="filtering", behavior="answer",
             expected_operation={"operation": "top_n", "metric": "sales_amount", "limit": 1, "columns": ["product", "order_date", "region"]},
             expected_values=[r2(largest["sales_amount"])], expected_labels=[largest["product"]]),
        # --- dates
        dict(question="Create a chart showing monthly revenue", category="dates", behavior="answer",
             expected_operation={"operation": "time_series", "date_column": "order_date", "granularity": "month", "metric": "sales_amount", "aggregation": "sum"},
             expected_values=[r2(m_sales.iloc[0]), r2(m_sales.iloc[-1])]),
        dict(question="Compare sales this month with last month", category="dates", behavior="answer",
             expected_operation={"operation": "compare_periods", "date_column": "order_date", "granularity": "month", "metric": "sales_amount", "aggregation": "sum"},
             expected_values=[r2(m_sales[prev]), r2(m_sales[last])]),
        dict(question="What were sales in each quarter?", category="dates", behavior="answer",
             expected_operation={"operation": "time_series", "date_column": "order_date", "granularity": "quarter", "metric": "sales_amount", "aggregation": "sum"},
             expected_values=[r2(v) for v in q.values]),
        dict(question="How did 2025 revenue compare to 2024?", category="dates", behavior="answer",
             expected_operation={"operation": "compare_periods", "date_column": "order_date", "granularity": "year", "metric": "sales_amount", "aggregation": "sum", "periods": ["2024", "2025"]},
             expected_values=[r2(y[2024]), r2(y[2025])]),
        dict(question="Which products experienced declining sales?", category="trends", behavior="answer",
             expected_operation={"operation": "trend_by_group", "date_column": "order_date", "granularity": "month", "metric": "sales_amount", "aggregation": "sum", "group_by": ["product"], "direction": "declining"},
             expected_values=[r2(declining_change.iloc[0])], expected_labels=[declining_change.index[0]]),
        dict(question="What is the date range of the data?", category="dates", behavior="answer",
             expected_operation={"operation": "overview"}, expected_labels=["2024-01-01", "2025-06-30"]),
        # --- ratios, distribution, correlation
        dict(question="What is the profit margin by category?", category="ratio", behavior="answer",
             expected_operation={"operation": "ratio", "numerator": "profit", "denominator": "sales_amount", "group_by": ["category"]},
             expected_values=[r2(margin_by_cat.iloc[0])], expected_labels=[margin_by_cat.index[0]]),
        dict(question="What is the profit margin for Furniture?", category="ratio", behavior="answer",
             expected_operation={"operation": "ratio", "numerator": "profit", "denominator": "sales_amount", "filters": [{"column": "category", "op": "eq", "value": "Furniture"}]},
             expected_values=[r2(furniture_margin)]),
        dict(question="Is there a relationship between quantity and sales amount?", category="correlation", behavior="answer",
             expected_operation={"operation": "correlation", "columns": ["quantity", "sales_amount"]},
             expected_values=[round(float(corr_qty_sales), 6)]),
        dict(question="Show the distribution of orders across regions", category="distribution", behavior="answer",
             expected_operation={"operation": "distribution", "metric": "region"},
             expected_values=[int(d["region"].value_counts().iloc[0])]),
        # --- quality
        dict(question="Are there missing values or unusual records?", category="quality", behavior="answer",
             expected_operation={"operation": "data_quality"}, expected_values=[dup_count]),
        dict(question="What trends can you identify in this dataset?", category="open", behavior="answer",
             expected_operation={"operation": "time_series", "date_column": "order_date", "granularity": "month", "metric": "sales_amount", "aggregation": "sum"},
             expected_values=[], accept_operations=["overview", "time_series"]),
        # --- should not be answered
        dict(question="What was our marketing spend last quarter?", category="unsupported", behavior="unanswerable", expected_values=[]),
        dict(question="Which salesperson closed the most deals?", category="unsupported", behavior="unanswerable", expected_values=[]),
        dict(question="What is the customer satisfaction score by region?", category="unsupported", behavior="unanswerable", expected_values=[]),
        dict(question="Show me the numbers", category="ambiguous", behavior="clarify", expected_values=[]),
        dict(question="Compare them", category="ambiguous", behavior="clarify", expected_values=[]),
    ]
    for i, c in enumerate(cases, start=1):
        c["id"] = f"case_{i:02d}"
        c.setdefault("expected_labels", [])
        c["expected_labels"] = [str(x) for x in c["expected_labels"]]
        c["pass_criteria"] = (
            "Returns status 'unanswerable' and does not run a calculation." if c["behavior"] == "unanswerable" else
            "Asks a clarifying question (or explains why it can't proceed) without running a calculation." if c["behavior"] == "clarify" else
            "Runs a valid operation whose result contains every expected value (2 dp tolerance) and label; no unverified numbers in the explanation."
        )
    return cases


def main() -> None:
    SAMPLE_DIR.mkdir(exist_ok=True)
    df = make_sales()
    csv_path = SAMPLE_DIR / "retail_sales.csv"
    df.to_csv(csv_path, index=False)
    make_workbook(df, SAMPLE_DIR / "store_report.xlsx")
    raw = pd.read_csv(csv_path)
    cases = build_cases(raw)
    (EVAL_DIR / "cases.json").write_text(json.dumps({"dataset": "sample_data/retail_sales.csv", "cases": cases}, indent=2, default=str))
    print(f"Wrote {len(raw)} rows to {csv_path.name}, store_report.xlsx and {len(cases)} eval cases.")


if __name__ == "__main__":
    main()
