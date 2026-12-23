"""Zippto Night Owl dashboard. Run: streamlit run app.py"""
from pathlib import Path
import pandas as pd, plotly.express as px, plotly.graph_objects as go, streamlit as st
import genai

DATA = Path(__file__).parent / "data" / "app"
st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")

@st.cache_data
def load():
    return pd.read_parquet(DATA / "orders.parquet")

df = load()
st.title("🌙 Zippto Night Owl")
st.caption("Cleaned, delivered orders. IST. Night = 00:00–04:00. Night delivery launched in week 9 (28 Sep 2026).")

sb = st.sidebar
sb.header("Filters")
sb.caption("For the Dashboard and Drill-down tabs.")
def pick(label, col):
    opts = sorted(df[col].dropna().unique())
    return sb.multiselect(label, opts, default=opts, key=col)
city, band, group = pick("City", "city"), pick("Hour band", "hour_band"), pick("Experiment group", "experiment_group")
lo, hi = sb.slider("Week (9–16 = since launch)", 1, 16, (9, 16), key="week")
f = df[df.city.isin(city) & df.hour_band.isin(band) & df.experiment_group.isin(group) & df.week.between(lo, hi)]
if f.empty:
    st.warning("No orders match these filters.")
    st.stop()

def kpis(x):
    k = x.customer_id.value_counts()
    return {"Orders": f"{len(x):,}", "GMV": f"₹{x.gmv.sum()/1e7:,.2f} Cr", "AOV": f"₹{x.gmv.mean():,.0f}",
            "Margin / order": f"₹{x.cm.mean():,.2f}", "After refunds": f"₹{(x.cm - x.refund).mean():,.2f}",
            "Repeat rate": f"{100*(k >= 2).mean():.1f}%", "On-time": f"{100*(x.delivered_minutes <= x.promised_minutes).mean():.1f}%"}

def summarise(x, by):
    g = x.assign(on_time=x.delivered_minutes <= x.promised_minutes, cm_ref=x.cm - x.refund).groupby(by)
    return g.agg(orders=("order_id", "size"), gmv=("gmv", "sum"), aov=("gmv", "mean"), margin_per_order=("cm", "mean"),
                 after_refunds=("cm_ref", "mean"), on_time_pct=("on_time", "mean")).assign(on_time_pct=lambda t: 100*t.on_time_pct).round(2).reset_index()

night = df[df.post_launch & df.is_night]
NIGHT_COST = 2300 * 56 * 4  # per city: cost per store-night x nights x night stores
ASSIGNED = {"control": 20902, "free_delivery": 21098}

def what_if(cities, waiver, fee, refund_cut):
    """8-week night result. Without the waiver, the control group is scaled up to all users."""
    base = night if waiver else night[night.experiment_group == "control"]
    scale = 1 if waiver else sum(ASSIGNED.values()) / ASSIGNED["control"]
    base = base[base.city.isin(cities)]
    paying = (base.delivery_fee > 0).sum() * scale
    var = (base.net_revenue - base.rider_cost - base.packaging_cost).sum() * scale + paying * (fee - 25)
    return len(base) * scale, var - NIGHT_COST * len(cities) - base.refund.sum() * scale * (1 - refund_cut / 100)

verdict, chat, sim, trend, drill, exp, fc = st.tabs(
    ["Verdict", "Ask the data", "What-if", "Dashboard", "Drill-down", "Experiment", "Night forecast"])

with verdict:
    st.error("**Night delivery is losing money.** End free night delivery, pause nights in Gurugram and Hyderabad, "
             "and give Bengaluru and Mumbai 6 weeks to break even after refunds.")
    st.caption("This screen uses all orders since launch; sidebar filters do not apply.")
    a, b, c = st.columns(3)
    a.metric("Margin per night order", f"₹{night.cm.mean():.2f}")
    b.metric("8-week night loss after refunds", f"₹{-(night.cm - night.refund).sum()/1e5:.2f} lakh")
    c.metric("Free-delivery lift: week 9 → week 16", "37% → 0%")
    steps = [("Net revenue", night.net_revenue.mean()), ("Rider", -night.rider_cost.mean()),
             ("Packaging", -night.packaging_cost.mean()), ("Night store", -night.store_cost.mean())]
    st.plotly_chart(go.Figure(go.Waterfall(x=[n for n, _ in steps] + ["Margin"], y=[v for _, v in steps] + [0],
        measure=["relative"] * 4 + ["total"], text=[f"₹{v:.1f}" for _, v in steps] + [f"₹{night.cm.mean():.1f}"]))
        .update_layout(title="Where one night order’s money goes"), width="stretch")
    per = night.groupby(["city", "store_id"]).size().div(56).rename("orders per night").reset_index()
    fig = px.bar(per, x="store_id", y="orders per night", color="city", title="Night stores against the break-even line (about 47)")
    fig.add_hline(y=47, line_dash="dash", annotation_text="break-even (approx.)")
    st.plotly_chart(fig, width="stretch")
    with st.expander("Could this be wrong?"):
        st.markdown("""- **Refunds:** the headline margin leaves them out. Including them makes nights worse (₹-34.44).
- **Randomisation:** signup tenure differs between groups (p = 0.009). Adjusting for it barely changes the result.
- **Confidence:** the lift is 14.9% (95% CI 10.3 to 19.4). The contribution loss per user is weaker evidence (p = 0.02).
- **Spillover:** both groups share stores and riders.
- **Time:** 8 weeks only, and the lift was still changing.
- **Scope:** the test covers the delivery fee, not whether night delivery should exist.""")

with sim:
    st.subheader("What would change the night result?")
    st.caption("Estimates, not facts. They assume demand does not change with the fee or with fewer cities.")
    cities = st.multiselect("Cities open at night", sorted(night.city.unique()), default=sorted(night.city.unique()))
    waiver = st.toggle("Keep free delivery for half the users (today)", value=True)
    fee = st.slider("Night delivery fee (₹)", 0, 60, 25, disabled=waiver)
    cut = st.slider("Reduce night refunds by (%)", 0, 100, 0)
    orders, profit = what_if(cities, waiver, 25 if waiver else fee, cut)
    a, b, c = st.columns(3)
    a.metric("Night orders (8 weeks)", f"{orders:,.0f}")
    b.metric("Night profit after refunds", f"₹{profit/1e5:,.2f} lakh")
    c.metric("Change from today", f"₹{(profit - what_if(sorted(night.city.unique()), True, 25, 0)[1])/1e5:+,.2f} lakh")

@st.cache_resource
def database():
    return genai.connect()

def secret(name, default=""):
    try:
        return st.secrets.get(name, default)
    except FileNotFoundError:
        return default

with chat:
    st.subheader("Ask a question in plain English")
    st.caption("The AI writes the SQL; the database calculates the numbers. Check the SQL: the AI can misread a question. "
               "Your question and the result rows are sent to Google Gemini.")
    for col, q in zip(st.columns(3), genai.EXAMPLES):
        if col.button(q):
            st.session_state.answer = (q, genai.EXAMPLES[q], genai.run_sql(database(), genai.EXAMPLES[q]), "Pre-written example query (no AI used).")
    key, model = secret("GEMINI_API_KEY"), secret("GEMINI_MODEL", "gemini-3.5-flash-lite")
    question = st.text_input("Your question", placeholder="Which city has the highest night refund rate?")
    if st.button("Ask", type="primary", disabled=not key) and question.strip():
        used = st.session_state.get("used", 0)
        if used >= 15:
            st.warning("Question limit for this visit reached.")
        else:
            st.session_state.used = used + 1
            previous = st.session_state.get("answer", ("",))[0]
            try:
                with st.spinner("Writing and running the query…"):
                    out = genai.ask(database(), question[:300], lambda p: genai.gemini(p, key, model), previous)
                st.session_state.answer = (question, *out)
            except Exception as e:
                st.session_state.pop("answer", None)
                st.error(f"The AI service did not respond ({type(e).__name__}). The examples above still work.")
    if not key:
        st.info("Free-text questions need a Gemini API key in the app secrets. The three examples work without one.")
    if "answer" in st.session_state:
        q, sql, table, text = st.session_state.answer
        st.markdown(f"**{q}**")
        st.write(text)
        if table is not None:
            st.dataframe(table, hide_index=True, width="stretch")
            nums = table.select_dtypes("number").columns
            if 1 < len(table) <= 40 and len(nums):
                st.plotly_chart(px.bar(table, x=table.columns[0], y=nums[-1]), width="stretch")
            st.download_button("Download CSV", table.to_csv(index=False), "answer.csv")
        if sql:
            with st.expander("SQL used", expanded=True):
                st.code(sql, language="sql")
with trend:
    k = kpis(f)
    for cols, items in [(st.columns(4), list(k.items())[:4]), (st.columns(4), list(k.items())[4:])]:
        for col, (name, value) in zip(cols, items):
            col.metric(name, value)
    st.caption("Repeat rate = customers with 2+ orders within the current selection (select only Night for the night repeat rate). "
               "Margin includes night store cost, spread over each store-night’s orders. Promise is 15 min at night, 10 min by day.")
    metric = st.selectbox("Metric", ["orders", "gmv", "aov", "margin_per_order", "after_refunds", "on_time_pct"], index=3)
    st.plotly_chart(px.line(summarise(f, ["week", "hour_band"]), x="week", y=metric, color="hour_band", markers=True), width="stretch")
    st.plotly_chart(px.bar(summarise(f, ["city", "hour_band"]), x="city", y=metric, color="hour_band", barmode="group"), width="stretch")
with drill:
    st.subheader("City → store → orders")
    st.dataframe(summarise(f, "city"), hide_index=True, width="stretch")
    c = st.selectbox("City to open", sorted(f.city.unique()))
    st.dataframe(summarise(f[f.city == c], "store_id"), hide_index=True, width="stretch")
    s = st.selectbox("Store to open", sorted(f[f.city == c].store_id.unique()))
    o = f[f.store_id == s]
    st.caption(f"{len(o):,} orders; latest 500 shown")
    st.dataframe(o.tail(500)[["order_id", "ts_ist", "hour_band", "experiment_group", "gmv", "delivery_fee", "refund", "store_cost", "cm"]], hide_index=True, width="stretch")
with exp:
    st.subheader("Free night delivery vs control")
    st.caption("Fixed view: all assigned users, since launch. Sidebar filters do not apply, so the randomised comparison stays valid.")
    n = df[df.post_launch & df.is_night]
    # assigned users per group, from experiment_assignment.csv
    size = {"control": 20902, "free_delivery": 21098}
    w = n.groupby(["week", "experiment_group"]).size().unstack()
    w = w / pd.Series(size)
    a, b, c3 = st.columns(3)
    per = n.experiment_group.value_counts() / pd.Series(size)
    a.metric("Night orders per user, free", f"{per['free_delivery']:.4f}")
    b.metric("Night orders per user, control", f"{per['control']:.4f}")
    c3.metric("Lift (95% CI 10.3% to 19.4%)", f"{100*(per['free_delivery']/per['control']-1):.1f}%")
    st.plotly_chart(px.line(w, markers=True, labels={"value": "night orders per user"}), width="stretch")
    st.plotly_chart(px.bar((100*(w.free_delivery/w.control - 1)).rename("lift %").reset_index(), x="week", y="lift %",
                           title="Weekly lift fades to zero"), width="stretch")
    st.dataframe(summarise(n, "experiment_group"), hide_index=True, width="stretch")
with fc:
    fx = pd.read_csv(DATA / "forecast.csv", parse_dates=["date"])
    st.plotly_chart(px.line(fx, x="date", y=["forecast", "low", "high"]), width="stretch")
    st.caption("Next 4 weeks after the data ends (23 Nov – 20 Dec 2026), all cities, assuming today’s setup. "
               "Weekday mean of the last 4 weeks; 14-day backtest error 3.7%. Band = 90th percentile backtest error. No holiday effects.")
