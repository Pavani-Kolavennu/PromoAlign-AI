# PromoAlign-AI engine

The engine reads the seven CSVs from the project-root
`data/retail_ai_hackathon_dataset/` directory. Paths are resolved relative to this
package, not the current working directory. Pass `data_dir` to a public function to
use another directory. Missing CSVs are
loaded as empty tables, and modules return empty results or a documented prediction
fallback when inputs are insufficient.

## Install

From the project root:

```powershell
python -m pip install -r ai_engine/requirements.txt
```

## Run tests

From the project root:

```powershell
python -m ai_engine.test_engine
```

Generate the full reproducible ML validation report from the project CSVs:

```powershell
python -m ai_engine.validate_engine
```

This writes `ai_engine/VALIDATION_REPORT.md` and exits non-zero if any validation
component fails.

## Call the engine

```python
from ai_engine import (
    analyze_customers,
    analyze_inventory,
    generate_promotion_recommendations,
    recommend_products,
    train_sales_model,
)

customers = analyze_customers()
inventory = analyze_inventory()
model = train_sales_model()
probability = model.predict_probability("C00001", "P0001", discount=0.10)
recommendations = recommend_products("C00001")
promotions = generate_promotion_recommendations(top_n=10)
```

Purchase probabilities are trained from `campaign_responses.converted`, using
observed exposed-but-not-converted rows as negative examples. Each training feature
uses only customer/product information and transaction/response history available
before that exposure. Evaluation uses the earliest 80% of distinct exposure dates for
training and the latest 20% for a chronological holdout; holdout response-history
features use training-period outcomes only. Split sizes, date, and class counts are
available on the model alongside holdout metrics at `model.metrics`. When evidence
is insufficient, `model.trained` is false and `model.fallback_reason` explains why.
The fallback score is an explicit weighted rule over category match, price sensitivity,
loyalty, and prior customer-product purchases; it is not reported as a trained model.

Promotion estimates assume historical average daily demand continues for seven days
(configurable with `forecast_days`), cap expected units at current stock, and assume
no unmeasured promotion uplift. Discount is capped at 30% and below the product's
positive-unit-profit limit. Public functions return JSON-compatible dictionaries
and lists; training returns a `SalesPredictionModel` for repeated scoring.
The promotion score weights inventory pressure and customer affinity at 30% each,
and demand and unit profitability at 20% each.
