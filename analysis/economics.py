"""Unit economics cuts, break-even, sensitivities (M2)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run_pipeline import build, ROOT

COLS = """count(*) orders, round(avg(gmv),1) aov, round(avg(net_revenue),1) net_rev, round(avg(rider_cost),1) rider,
 round(avg(packaging_cost),1) packaging, round(avg(store_cost),1) store, round(avg(cm),2) cm, round(avg(cm-refund),2) cm_after_refunds"""
Q = {
 "Since launch, by hour band": f"SELECT hour_band, {COLS} FROM orders_clean WHERE post_launch GROUP BY 1 ORDER BY 1",
 "Since launch, by city and hour band (store cost on empty nights is zero here: none exist)": f"SELECT city, hour_band, {COLS} FROM orders_clean WHERE post_launch GROUP BY 1,2 ORDER BY 1,2",
 "Night by week": f"SELECT week, {COLS} FROM orders_clean WHERE post_launch AND is_night GROUP BY 1 ORDER BY 1",
 "Night by experiment group": f"SELECT experiment_group, {COLS} FROM orders_clean WHERE post_launch AND is_night GROUP BY 1 ORDER BY 1",
 "Night by group and city": f"SELECT city, experiment_group, {COLS} FROM orders_clean WHERE post_launch AND is_night GROUP BY 1,2 ORDER BY 1,2",
 "Break-even night orders per store-night": """WITH v AS (SELECT city, avg(net_revenue-rider_cost-packaging_cost) u, count(*) k FROM orders_clean WHERE post_launch AND is_night GROUP BY 1),
 s AS (SELECT city, count(*) nights, max(store_cost) c FROM store_nights GROUP BY 1)
 SELECT city, round(k*1.0/nights,1) actual, round(c/u,1) breakeven, round(u,2) contribution_before_store FROM v JOIN s USING(city) ORDER BY 1""",
 "Store-night coverage": "SELECT count(*) store_nights, sum(store_cost) total_store_cost, count(*) - (SELECT count(DISTINCT (store_id, CAST(ts_ist AS DATE))) FROM orders_clean WHERE post_launch AND is_night) empty_store_nights FROM store_nights",
 "Data quality counts": """SELECT (SELECT count(*) FROM raw_orders) raw_rows, (SELECT count(*) FROM dedup) after_dedup,
 (SELECT count(*) FROM dedup WHERE is_test) test_rows, (SELECT count(*) FROM nontest) after_tests,
 (SELECT count(*) FROM nontest WHERE status='REFUNDED') refund_rows, (SELECT count(*) FROM nontest WHERE status='CANCELLED') cancelled,
 (SELECT count(*) FROM orders_clean) delivered,
 (SELECT count(*) FROM raw_orders WHERE city NOT IN ('Bengaluru','Mumbai','Gurugram','Hyderabad')) misspelt_city_rows""",
}
def main():
    con = build()
    md = ["# Unit economics tables\n"]
    for k, q in Q.items():
        df = con.execute(q).df()
        print(k, "\n", df.to_string(index=False), "\n")
        md.append(f"## {k}\n\n{df.to_markdown(index=False, floatfmt='.10g')}\n")
    (ROOT/"report/ECONOMICS_TABLES.md").write_text("\n".join(md))
if __name__ == "__main__":
    main()
