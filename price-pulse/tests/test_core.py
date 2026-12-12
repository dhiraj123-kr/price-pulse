import pandas as pd
from pricepulse.core import build_report, parse_size

def load():
    return [pd.read_csv(f"data/{f}.csv") for f in ("catalogue", "sales", "competitors")]

def test_parse_size():
    assert parse_size("2 x 250 g") == (500.0, "g")
    assert parse_size("Honey 1 L") == (1000.0, "ml")
    assert parse_size("Rice 5 kg") == (5000.0, "g")

def test_guardrail_always_holds():
    cat, sales, comp = load()
    for mm in (0.05, 0.15, 0.30):
        rep, _ = build_report(cat, sales, comp, sales.date.max(), min_margin=mm)
        assert (rep.new_price >= rep.floor).all()

def test_flags_present():
    cat, sales, comp = load()
    rep, _ = build_report(cat, sales, comp, sales.date.max())
    assert (rep.flag == "Overpriced").any() and (rep.flag == "Underpriced").any()

def test_old_data_excluded():
    cat, sales, comp = load()
    _, m = build_report(cat, sales, comp, sales.date.max())
    assert m.is_old.any()
