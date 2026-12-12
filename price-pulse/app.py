import pandas as pd
import streamlit as st
from pricepulse.core import build_report, whatif

st.set_page_config(page_title="Price Pulse", layout="wide")
st.title("Price Pulse")
st.caption("Every business has a pricing blind spot. Upload your catalogue, get a price for each product, with reasons.")

with st.sidebar:
    st.header("Your data")
    ups = {k: st.file_uploader(f"{k}.csv", type="csv") for k in ("catalogue", "sales", "competitors")}
    min_margin = st.slider("Minimum margin (guardrail)", 5, 40, 15) / 100
    elasticity = st.slider("Assumed price elasticity", -3.0, -0.3, -1.3, 0.1,
                           help="Assumption, not measured. Used only for simulated effects.")
    stale = st.number_input("Mark competitor data older than (days)", 3, 90, 14)
    st.info("Sample data is fictional. Real market data must come from official APIs, open datasets, "
            "or pages whose robots.txt and terms allow access.")

cat, sales, comp = (pd.read_csv(ups[k] or f"data/{k}.csv") for k in ("catalogue", "sales", "competitors"))
rep, m = build_report(cat, sales, comp, pd.to_datetime(sales.date).max(), min_margin, elasticity, int(stale))
dec = st.session_state.setdefault("decisions", {})
act = rep[rep.flag.isin(["Overpriced", "Underpriced", "Below margin floor"])]

c = st.columns(4)
c[0].metric("Products", len(rep))
c[1].metric("Overpriced", int((rep.flag == "Overpriced").sum()))
c[2].metric("Underpriced", int((rep.flag == "Underpriced").sum()))
c[3].metric("Guardrail compliance", f"{(rep.new_price >= rep.floor).mean():.0%}")

t1, t2, t3, t4, t5 = st.tabs(["Price position", "Recommendations", "What-if", "Evidence", "Metrics"])

with t1:
    v = rep[["sku", "name", "price", "cost", "margin", "mkt_min", "mkt_median", "mkt_max", "position",
             "units_30d", "trend_30d", "flag"]].copy()
    st.caption("Market columns are per 100 g / 100 ml, so pack sizes compare fairly.")
    st.dataframe(v.style.format({"margin": "{:.0%}", "trend_30d": "{:+.0%}", "mkt_min": "{:.1f}",
                                 "mkt_median": "{:.1f}", "mkt_max": "{:.1f}"}), use_container_width=True, hide_index=True)

with t2:
    if act.empty:
        st.success("No changes recommended.")
    for r in act.itertuples():
        with st.container(border=True):
            a, b = st.columns([4, 1])
            a.markdown(f"**{r.name}**  ·  {r.flag}  ·  ₹{r.price} → **₹{r.new_price}**")
            a.write(r.reason)
            state = dec.get(r.sku)
            if state:
                b.write(f"{'✅ Accepted' if state == 'accepted' else '❌ Rejected'}")
            else:
                if b.button("Accept", key=f"a{r.sku}"):
                    dec[r.sku] = "accepted"; st.rerun()
                if b.button("Reject", key=f"r{r.sku}"):
                    dec[r.sku] = "rejected"; st.rerun()

with t3:
    name = st.selectbox("Product", rep.name)
    r = rep[rep.name == name].iloc[0]
    new = st.slider("New price (₹)", int(r.price * 0.7), int(r.price * 1.3), int(r.new_price))
    base, sim = (whatif(r.units_30d, r.price, r.cost, p, elasticity) for p in (r.price, new))
    k = st.columns(3)
    k[0].metric("Units / 30d", f"{sim['units']:.0f}", f"{sim['units'] - base['units']:+.0f}")
    k[1].metric("Revenue / 30d", f"₹{sim['revenue']:,.0f}", f"{sim['revenue'] - base['revenue']:+,.0f}")
    k[2].metric("Margin", f"{sim['margin']:.0%}", f"{(sim['margin'] - base['margin'])*100:+.1f} pts")
    if new < r.floor:
        st.error(f"Below your margin floor (₹{int(r.floor)}). Price Pulse will not recommend this.")
    st.caption("Simulation using the assumed elasticity, not a measured result.")

with t4:
    name = st.selectbox("Product", rep.name, key="ev")
    sku = rep[rep.name == name].sku.iloc[0]
    e = m[m.sku == sku][["competitor", "listing_name", "price", "unit_price", "collected_on", "source", "age_days", "is_old"]]
    e = e.assign(status=e.is_old.map({True: "OLD, excluded", False: "fresh"})).drop(columns="is_old")
    st.dataframe(e, use_container_width=True, hide_index=True)
    st.caption(f"{int(m.sku.isna().sum())} listings could not be matched to any product and were ignored.")

with t5:
    pm = dict(zip(cat.sku, cat["product"])) if "product" in cat else {}
    if pm and "true_product" in m:
        L = m.drop_duplicates("listing_id")
        st.metric("Product match accuracy (synthetic labels)",
                  f"{(L.sku.map(pm).fillna('') == L.true_product.fillna('')).mean():.0%}")
    acc = act[act.sku.map(dec) == "accepted"]
    st.metric("Simulated 30-day profit change, accepted recommendations",
              f"{acc.d_profit_30d.sum() / rep.base_profit_30d.sum():+.1%}")
    st.metric("Simulated 30-day profit change, if all accepted",
              f"{act.d_profit_30d.sum() / rep.base_profit_30d.sum():+.1%}")
    st.caption("Projected gains are simulations under an assumed elasticity, not results.")
    if len(acc):
        st.download_button("Download accepted prices", acc[["sku", "name", "price", "new_price"]].to_csv(index=False),
                           "accepted_prices.csv")
