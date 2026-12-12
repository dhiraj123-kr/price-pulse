"""Price Pulse core: size parsing, product matching, price position, recommendation, what-if."""
import math
import re
import pandas as pd

SIZE_RE = re.compile(r"(?:(\d+)\s*[x×]\s*)?(\d+(?:\.\d+)?)\s*(kg|gm|g|ml|ltr|l)\b", re.I)
UNIT = {"kg": (1000, "g"), "g": (1, "g"), "gm": (1, "g"), "ml": (1, "ml"), "l": (1000, "ml"), "ltr": (1000, "ml")}
STOP = {"organic", "premium", "pure", "natural", "fresh", "raw", "pack", "of", "the", "and", "with",
        "by", "cold", "pressed", "extra", "virgin", "x"}


def parse_size(text):
    """'2 x 250 g' -> (500.0, 'g'); '1 L' -> (1000.0, 'ml'); None if no size found."""
    m = SIZE_RE.search(text)
    if not m:
        return None
    n = int(m.group(1) or 1)
    f, u = UNIT[m.group(3).lower()]
    return n * float(m.group(2)) * f, u


def tokens(text):
    text = SIZE_RE.sub(" ", text.lower())
    return {t for t in re.findall(r"[a-z]+", text) if t not in STOP}


def match_products(cat, comp, min_containment=0.6, min_jaccard=0.3):
    """Link each competitor listing to a catalogue SKU (same category + same base unit).
    Prices are compared per 100 g / 100 ml, so pack sizes and bundles do not distort them."""
    cat_tok = {r.sku: tokens(r.name) for r in cat.itertuples()}
    out = []
    for r in comp.itertuples():
        size = parse_size(r.listing_name)
        hits, best_key = [], (0, 0)
        if size:
            lt = tokens(r.listing_name)
            for c in cat.itertuples():
                if c.category != r.category or c.unit != size[1]:
                    continue
                ct = cat_tok[c.sku]
                inter = len(ct & lt)
                key = (inter / len(ct), inter / len(ct | lt))
                if key[0] >= min_containment and key[1] >= min_jaccard:
                    if key > best_key:
                        hits, best_key = [c.sku], key
                    elif key == best_key:
                        hits.append(c.sku)   # same product in another pack size: comparable by unit price
        d = r._asdict()
        d["listing_id"] = d.pop("Index")
        d.update(confidence=round(best_key[0], 2),
                 unit_price=(r.price / size[0] * 100) if size else None)
        for sku in (hits or [None]):
            out.append({**d, "sku": sku})
    return pd.DataFrame(out)


def whatif(units30, price, cost, new_price, elasticity):
    """Simulated 30-day outcome at new_price. Elasticity is an ASSUMPTION unless estimated from data."""
    u = units30 * (new_price / price) ** elasticity
    return dict(units=u, revenue=u * new_price, profit=u * (new_price - cost),
                margin=(new_price - cost) / new_price)


def _position(own, lo, med, hi):
    if own <= lo: return "Lowest"
    if own >= hi: return "Highest"
    if own < med * 0.97: return "Below median"
    if own > med * 1.03: return "Above median"
    return "At median"


def build_report(cat, sales, comp, as_of, min_margin=0.15, elasticity=-1.3, stale_days=14, min_comps=3):
    as_ts = pd.Timestamp(as_of)
    m = match_products(cat, comp)
    m["age_days"] = (as_ts - pd.to_datetime(m["collected_on"])).dt.days
    m["is_old"] = m["age_days"] > stale_days          # old data is marked and excluded from statistics
    s = sales.copy()
    s["date"] = pd.to_datetime(s["date"])
    d30 = pd.Timedelta(days=30)
    last = s[s.date > as_ts - d30].groupby("sku").units.sum()
    prev = s[(s.date <= as_ts - d30) & (s.date > as_ts - 2 * d30)].groupby("sku").units.sum()
    rows = []
    for r in cat.itertuples():
        mk = m[(m.sku == r.sku) & (~m.is_old)]
        u30, p30 = float(last.get(r.sku, 0)), float(prev.get(r.sku, 0))
        trend = (u30 / p30 - 1) if p30 else 0.0
        floor = math.ceil(r.cost / (1 - min_margin))   # guardrail: price >= cost / (1 - min margin)
        own_u = r.price / r.pack_qty * 100
        n = len(mk)
        row = dict(sku=r.sku, name=r.name, price=r.price, cost=r.cost, margin=1 - r.cost / r.price,
                   floor=floor, n_comps=n, units_30d=u30, trend_30d=trend, own_unit=own_u)
        new, flag, reason = r.price, "OK", "Priced in line with the market and sales are steady."
        if n >= min_comps:
            lo, med, hi = mk.unit_price.min(), mk.unit_price.median(), mk.unit_price.max()
            gap = own_u / med - 1
            row.update(mkt_min=lo, mkt_median=med, mkt_max=hi, gap_vs_median=gap,
                       position=_position(own_u, lo, med, hi))
            tgt = None
            if gap > 0.08 and trend < -0.10:
                tgt, flag = med * 1.03, "Overpriced"
                reason = (f"{gap:+.0%} above the market median (₹{med:.1f} per 100{r.unit}) while units fell "
                          f"{abs(trend):.0%} in 30 days. Moving close to the market should win back volume.")
            elif gap < -0.08 and trend > 0.10:
                tgt, flag = min(med * 0.97, own_u * 1.15), "Underpriced"
                reason = (f"{abs(gap):.0%} below the market median (₹{med:.1f} per 100{r.unit}) yet units grew "
                          f"{trend:.0%}. Demand is strong, so you are leaving margin on the table.")
            if tgt:
                new = int(max(round(tgt * r.pack_qty / 100), floor))
                if (flag == "Overpriced" and new >= r.price) or (flag == "Underpriced" and new <= r.price):
                    new, flag, reason = r.price, "OK", "Price gap exists but the margin floor blocks a better price."
        else:
            row.update(position="Not enough data")
            flag, reason = "Not enough data", f"Only {n} fresh comparable listing(s); need {min_comps} before advising."
        if r.price < floor and new < floor:
            new, flag = floor, "Below margin floor"
            reason = f"Current margin {row['margin']:.0%} is under your {min_margin:.0%} minimum. Raise to ₹{floor}."
        base = whatif(u30, r.price, r.cost, r.price, elasticity)
        res = whatif(u30, r.price, r.cost, new, elasticity)
        row.update(flag=flag, new_price=new, new_margin=res["margin"], reason=reason,
                   d_profit_30d=res["profit"] - base["profit"], d_revenue_30d=res["revenue"] - base["revenue"],
                   base_profit_30d=base["profit"])
        if flag in ("Overpriced", "Underpriced", "Below margin floor"):
            row["reason"] += (f" Expected margin {row['margin']:.0%} → {res['margin']:.0%}; "
                              f"simulated profit {row['d_profit_30d']:+,.0f} ₹/30d (assumed elasticity {elasticity}).")
        rows.append(row)
    return pd.DataFrame(rows), m
