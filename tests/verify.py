"""Independent pandas re-implementation of all 12 answers; must match the SQL."""
import sys, json
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run_pipeline import build, questions, RAW

o = pd.read_csv(RAW/"orders.csv")
utc = o.created_at.str.endswith("Z")
n_utc = int(utc.sum())
o["ts"] = pd.to_datetime(o.created_at.str.rstrip("Z"), format="ISO8601") + pd.to_timedelta(utc*330, unit="min")
o["city"] = o.city.str.strip().str.lower().map({"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru", "mumbai": "Mumbai",
    "bombay": "Mumbai", "gurugram": "Gurugram", "gurgaon": "Gurugram", "hyderabad": "Hyderabad", "hyd": "Hyderabad"})
assert o.city.notna().all(), "unmapped city"
assert o.groupby("order_id")[["ts", "gmv", "city", "status"]].nunique().max().max() == 1, "duplicate copies disagree"
u = o.drop_duplicates("order_id"); dups = len(o) - len(u); u = u[~u.is_test]
ref = u[u.status == "REFUNDED"]; refund = pd.Series((-ref.gmv).values, ref.order_id.str[:-2])
d = u[u.status == "DELIVERED"].copy()
assert refund.index.isin(d.order_id).all(), "orphan refund"
d["refund"] = d.order_id.map(refund).fillna(0); d["night"] = d.ts.dt.hour < 4
p = d[d.ts >= "2026-09-28"].copy(); N, D = p[p.night], p[~p.night]
s = pd.read_csv(RAW/"stores.csv"); c = json.loads((RAW/"cost_sheet.json").read_text())
rider = pd.read_csv(RAW/"cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
nights = (d.ts.max().normalize() - pd.Timestamp("2026-09-28")).days + 1
def var(x): return (c["gross_margin_on_goods"]*(x.gmv-x.discount) + x.delivery_fee - x.ts.dt.hour.map(rider) - c["packaging_cost_per_order"]).sum()
store = s.night_enabled.sum()*nights*c["night_store_cost_per_store_per_night_inr"]
city_cm = {k: (var(g) - s[(s.city == k) & s.night_enabled].shape[0]*nights*c["night_store_cost_per_store_per_night_inr"])/len(g) for k, g in N.groupby("city")}
k = N.customer_id.value_counts()
e = pd.read_csv(RAW/"experiment_assignment.csv").set_index("customer_id").experiment_group
per = N.customer_id.map(e).value_counts()/e.value_counts()

con = build()
sql = [con.execute(q).df() for _, q in questions()]
by = lambda i, col: dict(zip(sql[i].period, sql[i][col]))
def close(a, b, tol=0.011): assert abs(a-b) <= tol, (a, b)
close(sql[0].iloc[0, 0], len(d))
for city, v in zip(sql[1].city, sql[1].net_gmv): close(v, (p[p.city == city].gmv - p[p.city == city].refund).sum(), 1)
assert list(sql[1].city) == list((p.gmv-p.refund).groupby(p.city).sum().sort_values(ascending=False).index)
close(sql[2].iloc[0, 0], 100*len(N)/len(p))
for name, x in [("night", N), ("day", D)]:
    close(by(3, "aov")[name], x.gmv.mean())
    close(by(4, "on_time_pct")[name], 100*(x.delivered_minutes <= x.promised_minutes).mean())
    close(by(8, "refund_rate_pct")[name], 100*x.refund.sum()/x.gmv.sum(), .001)
close(by(5, "cm_per_order")["night"], (var(N)-store)/len(N)); close(by(5, "cm_per_order")["day"], var(D)/len(D))
assert sql[6].city[0] == min(city_cm, key=city_cm.get); close(sql[6].cm_per_night_order[0], min(city_cm.values()))
close(sql[7].repeat_rate_pct[0], 100*(k >= 2).mean())
close(sql[9].iloc[0, 0], dups); close(sql[10].iloc[0, 0], n_utc)
close(sql[11].free_delivery[0], per["free_delivery"], .0001); close(sql[11].control[0], per["control"], .0001)
close(sql[11].lift_pct[0], 100*(per["free_delivery"]/per["control"]-1))
close(con.execute("SELECT sum(store_cost) FROM orders_clean").fetchone()[0], store, 1)
print("ALL 12 ANSWERS MATCH the independent pandas implementation; store cost reconciles to", store)
