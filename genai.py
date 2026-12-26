"""Ask the data: the LLM writes SQL, DuckDB (read-only, no file/network access) computes."""
import json
from pathlib import Path
import duckdb, requests

PARQUET = Path(__file__).parent / "data" / "app" / "orders.parquet"
SCHEMA = """DuckDB table orders: one row per cleaned DELIVERED order, IST.
order_id, customer_id, store_id, city (Bengaluru, Mumbai, Gurugram, Hyderabad), ts_ist TIMESTAMP, week (1-16), hr,
hour_band ('00-04 Night','06-22 Day','22-24 Late'), experiment_group ('free_delivery','control'), gmv, discount,
refund (refunded amount, 0 if none), delivery_fee, net_revenue, rider_cost, packaging_cost, store_cost,
cm (contribution margin of the order, includes night store cost), promised_minutes, delivered_minutes,
post_launch BOOLEAN (on/after 2026-09-28), is_night BOOLEAN (00:00-04:00).
Rules: filter post_launch by default. BUT if the question says all weeks, all 16 weeks, all time, overall history or before launch, do NOT filter post_launch (for before launch use NOT post_launch). 'day' means NOT is_night. AOV=avg(gmv). Margin per order=avg(cm).
Net GMV=sum(gmv-refund). On-time %=100*avg((delivered_minutes<=promised_minutes)::INT). Refund rate=100*sum(refund)/sum(gmv).
Users assigned in the experiment: free_delivery 21098, control 20902 (includes users with no orders)."""
EXAMPLES = {  # pre-written and checked; work without any API key
    "Are night orders profitable in each city?": "SELECT city, round(avg(cm),2) AS margin_per_night_order FROM orders WHERE post_launch AND is_night GROUP BY 1 ORDER BY 2",
    "How did night orders change week by week for each group?": "SELECT week, experiment_group, count(*) AS night_orders FROM orders WHERE post_launch AND is_night GROUP BY 1,2 ORDER BY 1,2",
    "Which stores lose the most money at night?": "SELECT store_id, city, round(sum(cm)) AS night_margin_inr FROM orders WHERE post_launch AND is_night GROUP BY 1,2 ORDER BY 3 LIMIT 8",
}

def connect():
    con = duckdb.connect()
    con.execute(f"CREATE TABLE orders AS SELECT * FROM read_parquet('{PARQUET}')")
    con.execute("SET enable_external_access=false")
    con.execute("SET lock_configuration=true")
    return con

def run_sql(con, sql):
    statements = duckdb.extract_statements(sql)
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise ValueError("Only a single SELECT query is allowed.")
    cur = con.cursor()
    cur.execute(sql)
    return cur.fetch_df_chunk()  # first chunk only, so huge results cannot flood the page

def gemini(prompt, key, model):
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                      headers={"x-goog-api-key": key}, timeout=45,
                      json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0}})
    r.raise_for_status()
    return "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"]).strip()

def ask(con, question, llm, previous=""):
    """Returns (sql or None, dataframe or None, text). One retry if the SQL fails."""
    prompt = (f"{SCHEMA}\nPrevious question, for follow-ups: {previous}\nQuestion: {question}\n"
              "Reply with one DuckDB SELECT only, no explanation. If this table cannot answer it, reply exactly NO_ANSWER.")
    error = ""
    for _ in range(2):
        sql = llm(prompt + error).replace("```sql", "").replace("```", "").strip().rstrip(";")
        if sql == "NO_ANSWER":
            return None, None, "This dataset cannot answer that question."
        try:
            df = run_sql(con, sql)
            break
        except Exception as e:
            error = f"\nYour query {sql!r} failed: {e}. Fix it."
    else:
        return sql, None, "I could not write a working query. Try rephrasing."
    try:
        text = llm(f"Question: {question}\nSQL: {sql}\nResult rows: {json.dumps(df.head(30).to_dict('records'), default=str)}\n"
                   "Answer in at most 2 plain sentences using only these numbers. Do not speculate about causes.")
    except Exception:
        text = "The summary is unavailable; the table below is the database result."
    return sql, df, text
