"""Load raw files, clean in DuckDB, answer the 12 questions, export dashboard data."""
import json, re
from pathlib import Path
import duckdb, pandas as pd

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw"

def build():
    con = duckdb.connect()
    con.execute(f"CREATE TABLE raw_orders AS SELECT * FROM read_csv('{RAW}/orders.csv', header=true, types={{'created_at':'VARCHAR'}})")
    for name, f in [("stores", "stores"), ("experiment", "experiment_assignment"), ("rider_cost", "cost_rider_by_hour")]:
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_csv('{RAW}/{f}.csv', header=true)")
    cost = json.loads((RAW / "cost_sheet.json").read_text())
    con.register("cost", pd.DataFrame([{k: v for k, v in cost.items() if k != "notes"}]))
    con.execute((ROOT / "sql/01_clean.sql").read_text())
    return con

def questions():
    text = (ROOT / "sql/02_questions.sql").read_text()
    for block in re.split(r"(?m)^(?=-- Q\d+\.)", text):
        if block.strip():
            title, sql = block.split("\n", 1)
            yield title[3:], sql.strip()

def main():
    con = build()
    md = ["# Answer table\n"]
    summary = ["| Question | Answer |", "|---|---|"]
    for title, sql in questions():
        df = con.execute(sql).df()
        md.append(f"## {title}\n\n{df.to_markdown(index=False, floatfmt='.10g')}\n\n```sql\n{sql}\n```\n")
        summary.append(f"| {title} | " + "; ".join(", ".join(f"{c} = {v}" for c, v in zip(df.columns, row)) for row in df.itertuples(index=False)) + " |")
        print(title, "\n", df.to_string(index=False), "\n")
    md.insert(1, "\n".join(summary) + "\n")
    (ROOT / "report/ANSWERS.md").write_text("\n".join(md))
    cols = "order_id,customer_id,store_id,city,ts_ist,week,hr,hour_band,experiment_group,gmv,discount,refund,delivery_fee,net_revenue,rider_cost,packaging_cost,store_cost,cm,promised_minutes,delivered_minutes,post_launch,is_night"
    con.execute(f"COPY (SELECT {cols} FROM orders_clean ORDER BY ts_ist) TO '{ROOT}/data/app/orders.parquet' (FORMAT parquet, COMPRESSION zstd)")

if __name__ == "__main__":
    main()
