# Price Pulse (MVP)

Price recommendations for small businesses: own catalogue + sales + competitor listings → a price per product, with reasons.

## Run
```
pip install -r requirements.txt
python generate_data.py      # fictional GreenLeaf Organics data (40 products, 90 days of sales)
python run_demo.py           # CLI report + success metrics
python -m pytest             # tests
streamlit run app.py         # UI: position, recommendations (accept/reject), what-if, evidence, metrics
```
Upload your own `catalogue.csv`, `sales.csv`, `competitors.csv` in the sidebar (same columns as `data/`).
The starter data from the problem statement's GitHub folder can be dropped in if you map its columns to these.

## How it works
- **Matching** (`pricepulse/core.py`): parses sizes ("500 g", "1 kg", "2 x 250 g"), matches by category, unit and name tokens, compares per 100 g / 100 ml.
- **Position**: lowest / below median / at median / above median / highest, from fresh listings only (default: under 14 days). Old listings are marked and excluded.
- **Recommendation**: overpriced = above median and units falling; underpriced = below median and units rising; both capped by the guardrail `price >= cost / (1 - min margin)`. Needs 3+ fresh comparable listings, else it says so.
- It can say "raise the price". It never recommends below the floor.

## Honest limits
- Elasticity is a slider (assumed -1.3), not estimated; the sample sales have no price variation. All margin/profit effects are **simulations**.
- Matching is token-based; a mixed product ("Cashew Almonds Mix") is rejected by a Jaccard check, but unusual names will need a better matcher (embeddings or an LLM) plus human confirmation.
- Sample data is fictional. Metrics on it measure the pipeline, not the real market.

## Legal data
Allowed: uploaded/owner data, synthetic data, open datasets with a suitable licence, official APIs within terms, public pages whose robots.txt and terms allow it, at a polite rate. Not built, by design: scraping behind logins, bypassing CAPTCHAs/rate limits, personal data. Every listing carries `source` and `collected_on`. Advice is for one business's own prices only.

## Pitch notes (assumptions, not facts)
- **Segment first:** D2C brands (clean catalogues, own cost data, fast feedback).
- **Price:** ₹1,499/month for ~₹5 lakh monthly revenue (0.3% of revenue; one 2% margin gain on that revenue pays for itself).
- **Data cost per customer:** assume 40 products × 4 official-API/open-data lookups weekly; must be measured against real API terms before launch.
- **Value in week one:** upload CSV, first recommendations in minutes; owner accepts one change and sees the effect the following week.
