"""CLI demo: prints the report and the success metrics."""
import pandas as pd
from pricepulse.core import build_report

cat, sales, comp = (pd.read_csv(f"data/{f}.csv") for f in ("catalogue", "sales", "competitors"))
rep, m = build_report(cat, sales, comp, sales.date.max())
act = rep[rep.flag.isin(["Overpriced", "Underpriced", "Below margin floor"])]
print(act[["sku", "name", "price", "new_price", "flag"]].to_string(index=False))
for r in act.itertuples():
    print(f"\n{r.name}: {r.reason}")
pm = dict(zip(cat.sku, cat["product"]))
L = m.drop_duplicates("listing_id").copy()
L["pred"] = L.sku.map(pm)
acc = (L.pred.fillna("") == L.true_product.fillna("")).mean()
print(f"\nProduct match accuracy (synthetic labels, {len(L)} listings): {acc:.0%}")
print(f"Guardrail compliance: {(rep.new_price >= rep.floor).mean():.0%}")
print(f"Simulated 30-day profit change if all accepted: {act.d_profit_30d.sum()/rep.base_profit_30d.sum():+.1%} (simulation, assumed elasticity)")
