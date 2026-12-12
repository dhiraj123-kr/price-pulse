"""Generate FICTIONAL sample data (GreenLeaf Organics). Nothing here is scraped."""
import numpy as np, pandas as pd
from datetime import date, timedelta

rng = np.random.default_rng(42)
AS_OF = date(2026, 12, 12)
BRANDS = ["NatureNest", "DesiHarvest", "BioBazaar", "FreshBasket"]
# name, category, unit, pack sizes, market price per 100 g/ml (₹)
BASES = [("Almonds", "Dry Fruits", "g", (250, 500), 95), ("Cashews", "Dry Fruits", "g", (250, 500), 110),
 ("Walnut Kernels", "Dry Fruits", "g", (250, 500), 120), ("Raisins", "Dry Fruits", "g", (250, 500), 45),
 ("Quinoa", "Grains", "g", (500, 1000), 28), ("Brown Rice", "Grains", "g", (1000, 5000), 9),
 ("Rolled Oats", "Grains", "g", (500, 1000), 14), ("Chia Seeds", "Seeds", "g", (250, 500), 55),
 ("Flax Seeds", "Seeds", "g", (250, 500), 22), ("Pumpkin Seeds", "Seeds", "g", (200, 500), 70),
 ("Coconut Oil", "Oils", "ml", (500, 1000), 60), ("Olive Oil", "Oils", "ml", (500, 1000), 120),
 ("Mustard Oil", "Oils", "ml", (500, 1000), 25), ("Honey", "Sweeteners", "g", (250, 500), 40),
 ("Jaggery Powder", "Sweeteners", "g", (500, 1000), 12), ("Green Tea", "Beverages", "g", (100, 250), 70),
 ("Masala Chai", "Beverages", "g", (250, 500), 35), ("Peanut Butter", "Spreads", "g", (340, 500), 38),
 ("Apple Cider Vinegar", "Pantry", "ml", (500, 750), 30), ("Moringa Powder", "Superfoods", "g", (100, 200), 55)]
OVER, UNDER = {1, 10, 20, 30}, {4, 13, 25, 36}
DISTRACTORS = [("Almond Milk 1 L", "Beverages"), ("Peanut Chikki 250 g", "Snacks"), ("Almond Butter 340 g", "Spreads"),
 ("Coconut Water 500 ml", "Beverages"), ("Gift Box Dry Fruits 500 g", "Dry Fruits"), ("Cashew Almonds Mix 250 g", "Dry Fruits"),
 ("Basmati Rice 1 kg", "Grains"), ("Walnut Oil 250 ml", "Oils")]


def fmt(q, u):
    return f"{q/1000:g} {'kg' if u == 'g' else 'L'}" if q >= 1000 else f"{q:g} {u}"


cat, sales, comp = [], [], []
for name, c, u, sizes, p100 in BASES:
    for size in sizes:
        i = len(cat)
        sku = f"GL{i+1:03d}"
        mp = p100 * size / 100
        factor = 1.22 if i in OVER else 0.84 if i in UNDER else rng.uniform(0.97, 1.04)
        ratio = 0.60 if i in OVER else 0.80 if i in UNDER else rng.uniform(0.55, 0.72)
        price = round(mp * factor)
        cat.append(dict(sku=sku, product=name, name=f"{name} {fmt(size, u)}", category=c, pack_qty=size, unit=u,
                        cost=round(mp * ratio, 1), price=price, stock=int(rng.integers(10, 200))))
        trend = 0.55 if i in OVER else 1.6 if i in UNDER else rng.uniform(0.92, 1.08)
        base = rng.uniform(2, 8)
        for d in range(90):
            day = AS_OF - timedelta(days=89 - d)
            sales.append(dict(date=day.isoformat(), sku=sku, units=int(rng.poisson(base * (1 + (trend - 1) * d / 89)))))
        special = i in OVER | UNDER
        for b in rng.choice(BRANDS, 4 if special else int(rng.integers(3, 5)), replace=False):
            mult = float(rng.choice([1, 1, 2, 0.5]))
            q = size * mult
            lp = round(p100 * q / 100 * rng.normal(1, 0.04) * (0.97 if mult > 1 else 1))
            s = f"2 x {fmt(q / 2, u)}" if (rng.random() < 0.2 and q % 2 == 0) else fmt(q, u)
            lname = [f"{b} {name} {s}", f"{name} - {s} | {b}", f"{b} Premium {name} (Organic) {s}"][int(rng.integers(0, 3))]
            old = (not special) and rng.random() < 0.12
            comp.append(dict(competitor=b, listing_name=lname, category=c, price=lp,
                             collected_on=(AS_OF - timedelta(days=50 if old else int(rng.integers(0, 11)))).isoformat(),
                             source="synthetic-demo (fictional)", true_product=name))
for n, c in DISTRACTORS:
    comp.append(dict(competitor=str(rng.choice(BRANDS)), listing_name=n, category=c, price=int(rng.integers(80, 400)),
                     collected_on=AS_OF.isoformat(), source="synthetic-demo (fictional)", true_product=None))
pd.DataFrame(cat).to_csv("data/catalogue.csv", index=False)
pd.DataFrame(sales).to_csv("data/sales.csv", index=False)
pd.DataFrame(comp).to_csv("data/competitors.csv", index=False)
print(f"{len(cat)} products, {len(sales)} sales rows, {len(comp)} competitor listings")
