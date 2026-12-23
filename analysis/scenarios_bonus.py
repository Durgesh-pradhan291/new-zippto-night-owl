"""Decision scenarios and bonus: day behaviour of night users, 4-week night forecast."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run_pipeline import build, ROOT, RAW

def scenarios(o, sn):
    """8-week night contribution. 'No waiver' scales the control arm up to all assigned users."""
    e = pd.read_csv(RAW/"experiment_assignment.csv")
    scale = len(e)/(e.experiment_group == "control").sum()
    n = o[o.post_launch & o.is_night].assign(var=lambda d: d.net_revenue - d.rider_cost - d.packaging_cost)
    cost = sn.groupby("city").store_cost.sum()
    now = n.groupby("city").agg(orders=("var", "size"), var=("var", "sum"), refund=("refund", "sum"))
    free = n[n.experiment_group == "control"].groupby("city").agg(orders=("var", "size"), var=("var", "sum"), refund=("refund", "sum"))*scale
    rows = []
    for name, t, keep, mult in [("A. Today (half waived)", now, list(cost.index), {}),
            ("B. Waiver removed for all", free, list(cost.index), {}),
            ("C. B + pause Gurugram and Hyderabad", free, ["Bengaluru", "Mumbai"], {}),
            ("D. B + 2 night stores in Gurugram and Hyderabad (assumes no orders lost)", free, list(cost.index), {"Gurugram": .5, "Hyderabad": .5})]:
        c = sum(cost[x]*mult.get(x, 1) for x in keep)
        k = t.loc[keep].sum()
        rows.append((name, round(k.orders), round((k["var"]-c)/k.orders, 2), round(k["var"]-c), round(k["var"]-c-k.refund)))
    s = pd.DataFrame(rows, columns=["scenario", "night_orders", "cm_per_order", "cm_8wk_inr", "after_refunds_8wk_inr"])
    city = pd.DataFrame({"cm_no_waiver": (free["var"]-cost)/free.orders, "after_refunds": (free["var"]-cost-free.refund)/free.orders}).round(2).reset_index()
    return s, city

def day_behaviour(o):
    """Weekly DAY orders per user, 8 weeks before vs after launch, night adopters vs others."""
    users = pd.read_csv(RAW/"experiment_assignment.csv")[["customer_id"]]
    adopters = set(o[o.post_launch & o.is_night].customer_id)
    d = o[~o.is_night]
    for name, m in [("pre", ~d.post_launch), ("post", d.post_launch)]:
        users[name] = users.customer_id.map(d[m].groupby("customer_id").size()).fillna(0)/8
    users["group"] = np.where(users.customer_id.isin(adopters), "night users", "never ordered at night")
    t = users.groupby("group").agg(users=("pre", "size"), day_per_week_before=("pre", "mean"), day_per_week_after=("post", "mean")).reset_index()
    t["change"] = t.day_per_week_after - t.day_per_week_before
    return t.round(4)

def forecast(o):
    y = o[o.post_launch & o.is_night].groupby([o.ts_ist.dt.normalize()]).size().asfreq("D", fill_value=0)
    def predict(train, idx, method):
        if method == "weekday mean, last 4 weeks":
            r = train.iloc[-28:]; m = r.groupby(r.index.dayofweek).mean()
            return pd.Series([m[d.dayofweek] for d in idx], idx)
        if method == "same day last week":
            return pd.Series(np.resize(train.iloc[-7:].values, len(idx)), idx)
        t = np.arange(len(train)); b, a = np.polyfit(t, train.values, 1)
        return pd.Series(a + b*(len(train) + np.arange(len(idx))), idx)
    methods = ["weekday mean, last 4 weeks", "same day last week", "linear trend"]
    test = y.iloc[-14:]
    bt = pd.DataFrame([(m, (abs(predict(y.iloc[:-14], test.index, m) - test)/test).mean()*100) for m in methods], columns=["method", "backtest_mape_pct"])
    best = bt.sort_values("backtest_mape_pct").method.iloc[0]
    idx = pd.date_range(y.index[-1] + pd.Timedelta(days=1), periods=28)
    p = predict(y, idx, best)
    half = np.quantile(abs(predict(y.iloc[:-14], test.index, best) - test), .9)
    f = pd.DataFrame({"date": idx.date, "forecast": p.round().values, "low": (p-half).round().values, "high": (p+half).round().values})
    return bt.round(2), f

def main():
    con = build()
    o = con.execute("SELECT * FROM orders_clean").df(); sn = con.execute("SELECT * FROM store_nights").df()
    s, city = scenarios(o, sn); bt, f = forecast(o)
    f.to_csv(ROOT/"data/app/forecast.csv", index=False)
    out = {"Scenarios (8 weeks)": s, "Night CM per order with waiver removed, by city": city,
           "Day orders: night users vs others (descriptive, not causal)": day_behaviour(o),
           "Forecast backtest (last 14 days held out)": bt,
           "4-week night forecast, weekly totals": f.assign(week=np.arange(28)//7+1).groupby("week")[["forecast"]].sum().reset_index()}
    md = ["# Scenarios and bonus\n"]
    for k, v in out.items():
        print(k, "\n", v.to_string(index=False), "\n")
        md.append(f"## {k}\n\n{v.to_markdown(index=False, floatfmt='.10g')}\n")
    (ROOT/"report/SCENARIOS_BONUS.md").write_text("\n".join(md))
if __name__ == "__main__":
    main()
