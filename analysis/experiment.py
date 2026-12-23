"""Randomisation checks, ITT effects with 95% CIs, novelty, waiver economics. Unit = assigned user."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
import statsmodels.api as sm
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run_pipeline import build, ROOT, RAW

def welch(a, b):
    d = a.mean() - b.mean()
    se = np.sqrt(a.var(ddof=1)/len(a) + b.var(ddof=1)/len(b))
    return d, d - 1.96*se, d + 1.96*se, 2*stats.norm.sf(abs(d/se))

def ratio(num, den):
    """Per-order mean with user-level (clustered) standard error, delta method."""
    r = num.sum()/den.sum()
    return r, np.sqrt(np.var(num - r*den, ddof=1)/len(num))/den.mean()

def main():
    con = build()
    o = con.execute("SELECT * FROM orders_clean").df()
    users = pd.read_csv(RAW/"experiment_assignment.csv").merge(pd.read_csv(RAW/"customers.csv"), on="customer_id")
    o["var_cm"] = o.net_revenue - o.rider_cost - o.packaging_cost
    o["cm_refund"] = o.var_cm - o.refund
    post, night = o.post_launch, o.is_night
    def add(name, mask, col=None):
        g = o[mask].groupby("customer_id")
        users[name] = users.customer_id.map(g.size() if col is None else g[col].sum()).fillna(0)
    add("pre_orders", ~post); add("pre_gmv", ~post, "gmv")
    add("night_orders", post & night); add("day_orders", post & ~night); add("all_orders", post)
    add("night_gmv", post & night, "gmv"); add("all_gmv", post, "gmv")
    add("night_cm", post & night, "var_cm"); add("contribution", post, "var_cm"); add("contribution_after_refunds", post, "cm_refund")
    users["night_converted"] = (users.night_orders > 0).astype(float)
    users["any_converted"] = (users.all_orders > 0).astype(float)
    users["tenure_days"] = (pd.Timestamp("2026-09-28") - pd.to_datetime(users.signup_date)).dt.days
    F = users[users.experiment_group == "free_delivery"]; C = users[users.experiment_group == "control"]

    bal = []
    n = [len(F), len(C)]
    bal.append(("Sample ratio (50/50)", n[0], n[1], stats.chisquare(n).pvalue))
    ct = pd.crosstab(users.city, users.experiment_group)
    bal.append(("City mix (chi-square)", None, None, stats.chi2_contingency(ct).pvalue))
    for m in ["tenure_days", "pre_orders", "pre_gmv"]:
        bal.append((m, F[m].mean(), C[m].mean(), welch(F[m], C[m])[3]))
    balance = pd.DataFrame(bal, columns=["check", "free_delivery", "control", "p_value"])

    rows = []
    for m in ["night_converted", "any_converted", "night_orders", "day_orders", "all_orders", "night_gmv", "all_gmv",
              "night_cm", "contribution", "contribution_after_refunds"]:
        d, lo, hi, p = welch(F[m], C[m])
        rows.append((m + " per user", F[m].mean(), C[m].mean(), d, lo, hi, p))
    for label, num in [("AOV per night order", "night_gmv"), ("Variable CM per night order (before store cost)", "night_cm")]:
        (a, sa), (b, sb) = ratio(F[num], F.night_orders), ratio(C[num], C.night_orders)
        d, se = a-b, np.hypot(sa, sb)
        rows.append((label, a, b, d, d-1.96*se, d+1.96*se, 2*stats.norm.sf(abs(d/se))))
    effects = pd.DataFrame(rows, columns=["metric", "free_delivery", "control", "diff", "ci_low", "ci_high", "p_value"])

    # CUPED: remove variance explained by pre-launch orders
    cuped = []
    for m in ["night_orders", "day_orders", "contribution"]:
        theta = np.cov(users[m], users.pre_orders)[0, 1]/users.pre_orders.var()
        adj = users[m] - theta*(users.pre_orders - users.pre_orders.mean())
        d, lo, hi, p = welch(adj[users.experiment_group == "free_delivery"], adj[users.experiment_group == "control"])
        cuped.append((m, d, lo, hi, p))
    cuped = pd.DataFrame(cuped, columns=["metric", "diff", "ci_low", "ci_high", "p_value"])

    # Regression adjustment for the tenure imbalance, pre-launch orders and city
    X = sm.add_constant(pd.get_dummies(users.city, drop_first=True, dtype=float).assign(
        treat=(users.experiment_group == "free_delivery").astype(float), tenure=users.tenure_days, pre=users.pre_orders))
    adj = []
    for m in ["night_orders", "day_orders", "all_orders", "contribution"]:
        fit = sm.OLS(users[m], X).fit(cov_type="HC1")
        adj.append((m, fit.params["treat"], *fit.conf_int().loc["treat"], fit.pvalues["treat"]))
    adjusted = pd.DataFrame(adj, columns=["metric", "diff", "ci_low", "ci_high", "p_value"])

    weekly = []
    for w in range(9, 17):
        k = o[night & (o.week == w)].groupby("customer_id").size()
        v = users.customer_id.map(k).fillna(0)
        f, c = v[users.experiment_group == "free_delivery"], v[users.experiment_group == "control"]
        d, lo, hi, p = welch(f, c)
        weekly.append((w, f.mean(), c.mean(), 100*d/c.mean(), 100*lo/c.mean(), 100*hi/c.mean()))
    weekly = pd.DataFrame(weekly, columns=["week", "free_delivery", "control", "lift_pct", "ci_low", "ci_high"])
    # Novelty test: per-user change in weekly night orders, late (wk 13-16) minus early (wk 9-12)
    early = o[night & o.week.between(9, 12)].groupby("customer_id").size()
    late = o[night & o.week.between(13, 16)].groupby("customer_id").size()
    chg = users.customer_id.map(late).fillna(0) - users.customer_id.map(early).fillna(0)
    nd = welch(chg[users.experiment_group == "free_delivery"], chg[users.experiment_group == "control"])
    novelty = pd.DataFrame([nd], columns=["late_minus_early_diff", "ci_low", "ci_high", "p_value"])
    return {"balance": balance, "effects": effects, "cuped": cuped, "regression_adjusted": adjusted, "weekly": weekly, "novelty": novelty}

if __name__ == "__main__":
    out = main()
    md = ["# Experiment tables\n"]
    for k, v in out.items():
        print(k, "\n", v.round(4).to_string(index=False), "\n")
        md.append(f"## {k}\n\n{v.round(4).to_markdown(index=False)}\n")
    (ROOT/"report/EXPERIMENT_TABLES.md").write_text("\n".join(md))
