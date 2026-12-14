# PromoAlign AI Engine — ML Validation Report

- Generated (UTC): 2026-12-14T08:37:22+00:00
- Project root: `D:\TCS Hackathon\PromoAlign-AI`
- Dataset source: `data/retail_ai_hackathon_dataset/`
- Reproduce with: `python -m ai_engine.validate_engine`
- Runtime: Python 3.13.7, pandas 3.0.5, NumPy 2.3.4, scikit-learn 1.9.1

## Dataset inventory

| CSV | Rows | Columns |
| --- | --- | --- |
| customers.csv | 1200 | 9 |
| products.csv | 120 | 10 |
| transactions.csv | 29057 | 9 |
| daily_sales.csv | 24644 | 7 |
| inventory_daily.csv | 86400 | 8 |
| promotions.csv | 220 | 9 |
| campaign_responses.csv | 18000 | 10 |

## 1. Sales prediction

**Result: PASS**

- Logistic Regression trained: **True**
- Labeled exposure samples: 18,000
- Training samples: 15,287; holdout samples: 2,713
- Split: chronological_by_exposure_date; holdout starts 2025-05-25
- Training labels: `{'0': 13145, '1': 2142}`; holdout labels: `{'0': 2354, '1': 359}`
- All exposure labels: `{'0': 15499, '1': 2501}` (majority/minority ratio: 6.1971)
- Class imbalance handling: `class_weight='balanced'` — True

### Chronological holdout metrics

| Metric | Measured value |
| --- | --- |
| accuracy | 0.6163 |
| precision | 0.1872 |
| recall | 0.5682 |
| f1 | 0.2816 |
| roc_auc | 0.6389 |
| majority-class accuracy baseline (reference) | 0.8677 |

ROC-AUC is reported only when both labels occur in the holdout.
Performance note: holdout accuracy is below the majority-class baseline (0.6163 vs 0.8677). The ROC-AUC indicates limited ranking signal; class-weighted probabilities are not calibrated and should not be interpreted as production-grade likelihoods.

### Sample unseen customer-product probabilities (10% discount)

| Customer ID | Product ID | Previously bought? | Probability | In [0, 1] |
| --- | --- | --- | --- | --- |
| C00001 | P0025 | False | 0.9203 | True |
| C00002 | P0025 | False | 0.9152 | True |
| C00003 | P0003 | False | 0.9146 | True |
| C00004 | P0006 | False | 0.8924 | True |
| C00005 | P0006 | False | 0.9050 | True |

### Leakage checks

| Check | Result |
| --- | --- |
| Training dates strictly precede holdout dates | True |
| Holdout lag response rates use training-period rows only | True |
| Target/post-outcome columns excluded from features | True |
| Transaction history is truncated before each exposure; same-day exposure outcomes are grouped | Verified in `_make_exposure_features` |

## 2. Product recommendation

**Result: PASS** — tested 5 distinct customers; 15 recommended items checked.

| Customer ID | Preferred category | Previously purchased (up to 5 latest distinct) | Recommended products (ID and similarity) |
| --- | --- | --- | --- |
| C00001 | Beauty | P0097 (Home Item 097), P0035 (Grocery Item 035), P0075 (Beauty Item 075), P0052 (Grocery Item 052), P0001 (Beauty Item 001) | P0117 (0.524); P0002 (0.523); P0120 (0.519) |
| C00002 | Beauty | P0002 (Home Item 002), P0061 (Electronics Item 061), P0058 (Home Item 058), P0102 (Fashion Item 102), P0074 (Beauty Item 074) | P0097 (0.546); P0071 (0.535); P0057 (0.533) |
| C00003 | Fashion | P0054 (Fashion Item 054), P0079 (Fashion Item 079), P0094 (Fashion Item 094), P0063 (Fashion Item 063), P0067 (Fashion Item 067) | P0005 (0.543); P0021 (0.538); P0028 (0.538) |
| C00004 | Grocery | P0058 (Home Item 058), P0060 (Grocery Item 060), P0114 (Home Item 114), P0040 (Grocery Item 040), P0039 (Grocery Item 039) | P0015 (0.540); P0016 (0.536); P0086 (0.534) |
| C00005 | Grocery | P0070 (Grocery Item 070), P0115 (Grocery Item 115), P0110 (Grocery Item 110), P0093 (Electronics Item 093), P0009 (Grocery Item 009) | P0073 (0.551); P0043 (0.541); P0098 (0.531) |

Recommendation checks: no previously purchased item is returned; similarity scores are in [0, 1]; items have positive-margin explanations and positive current stock.

## 3. Customer analysis

**Result: PASS** — 1,200 customer records checked.

| Customer ID | Recency (days) | Frequency | Monetary | Average spending | Segment |
| --- | --- | --- | --- | --- | --- |
| C00001 | 12 | 20 | 133946.6900 | 6697.3345 | Occasional |
| C00002 | 13 | 17 | 89481.0500 | 5263.5912 | Occasional |
| C00003 | 5 | 33 | 193295.9500 | 5857.4530 | Loyal |
| C00004 | 9 | 23 | 130532.2900 | 5675.3170 | Occasional |
| C00005 | 2 | 22 | 104126.8800 | 4733.0400 | Budget |

### Segment counts

| Segment | Customers |
| --- | --- |
| At Risk | 3 |
| Budget | 265 |
| Loyal | 425 |
| Occasional | 428 |
| Premium | 79 |

Frequency and monetary values were cross-checked against dated transaction rows and `line_revenue` sums.

## 4. Inventory analysis

**Result: PASS** — 120 products analyzed; observed low stock: 0; excess stock: 109.

| Product ID | Product | Current stock | Avg daily demand | Days remaining | Status |
| --- | --- | --- | --- | --- | --- |
| P0001 | Beauty Item 001 | 213.0000 | 4.0833 | 52.1633 | Excess |
| P0002 | Home Item 002 | 279.0000 | 2.8889 | 96.5769 | Excess |
| P0003 | Fashion Item 003 | 205.0000 | 3.3556 | 61.0927 | Excess |
| P0004 | Fashion Item 004 | 171.0000 | 2.9889 | 57.2119 | Excess |
| P0005 | Fashion Item 005 | 213.0000 | 3.0167 | 70.6077 | Excess |
| P0006 | Grocery Item 006 | 143.0000 | 3.2167 | 44.4560 | Healthy |
| P0007 | Electronics Item 007 | 174.0000 | 3.2944 | 52.8162 | Excess |
| P0008 | Grocery Item 008 | 221.0000 | 2.9611 | 74.6341 | Excess |
| P0009 | Grocery Item 009 | 271.0000 | 3.4500 | 78.5507 | Excess |
| P0010 | Home Item 010 | 283.0000 | 3.4611 | 81.7657 | Excess |

Threshold verification: Low means days remaining <= 7; Excess means days remaining >= 45; other stocked products with demand are Healthy. The supplied CSV has 0 Low products, so no observed low-stock case is available to sample.

## 5. Promotion recommendation

**Result: PASS** — generated 120 recommendations; showing 10.

| Product ID | Product | Target segment | Discount | Est. revenue | Est. profit | Risk | Explanation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P0036 | Grocery Item 036 | Budget | 10.00% | 8813.7504 | 1963.7184 | Low | Excess stock and affinity for the Grocery category support a 10% targeted offer; estimated purchase probability is 90%. Unit profit remains positive. |
| P0044 | Home Item 044 | Occasional | 10.00% | 65001.7774 | 14741.7914 | Low | Excess stock and affinity for the Home category support a 10% targeted offer; estimated purchase probability is 90%. Unit profit remains positive. |
| P0049 | Electronics Item 049 | Loyal | 10.00% | 4175.2557 | 898.1357 | Low | Excess stock and affinity for the Electronics category support a 10% targeted offer; estimated purchase probability is 88%. Unit profit remains positive. |
| P0014 | Sports Item 014 | Loyal | 10.00% | 85321.9822 | 17925.9464 | Low | Excess stock and affinity for the Sports category support a 10% targeted offer; estimated purchase probability is 90%. Unit profit remains positive. |
| P0051 | Sports Item 051 | Loyal | 10.00% | 23950.7107 | 5608.5123 | Low | Excess stock and affinity for the Sports category support a 10% targeted offer; estimated purchase probability is 87%. Unit profit remains positive. |
| P0059 | Fashion Item 059 | Loyal | 10.00% | 38960.4614 | 8875.9170 | Low | Excess stock and affinity for the Fashion category support a 10% targeted offer; estimated purchase probability is 90%. Unit profit remains positive. |
| P0101 | Home Item 101 | Budget | 10.00% | 5892.0477 | 1191.7783 | Low | Excess stock and affinity for the Home category support a 10% targeted offer; estimated purchase probability is 91%. Unit profit remains positive. |
| P0119 | Fashion Item 119 | Loyal | 8.00% | 27282.4736 | 6949.3317 | Low | Healthy inventory and affinity for the Fashion category support a 8% targeted offer; estimated purchase probability is 88%. Unit profit remains positive. |
| P0041 | Beauty Item 041 | Budget | 10.00% | 97338.2536 | 17535.9529 | Low | Excess stock and affinity for the Beauty category support a 10% targeted offer; estimated purchase probability is 88%. Unit profit remains positive. |
| P0050 | Electronics Item 050 | Loyal | 10.00% | 22656.4492 | 4030.9534 | Low | Excess stock and affinity for the Electronics category support a 10% targeted offer; estimated purchase probability is 86%. Unit profit remains positive. |

- Allowed discount range (5%–30%): True
- Positive unit profit and consistent estimated profit: True
- Estimated revenue consistency and probability bounds: True
- Revenue/profit use the engine's documented forecast: historical daily demand for seven days, capped at stock; no uplift assumed.

## Final results

| Component | Result |
| --- | --- |
| Sales prediction | PASS |
| Product recommendation | PASS |
| Customer analysis | PASS |
| Inventory analysis | PASS |
| Promotion recommendation | PASS |

**Overall: PASS**

The report uses only the available project CSVs; no model metric or prediction was hardcoded.
