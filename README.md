# PromoAlign-AI

PromoAlign AI combines a FastAPI backend, a React/Vite frontend, and the CSV-backed
recommendation engine in `ai_engine/`.

## Database password

For local development, the app defaults to SQLite at
`backend/promoalign.db`; no password is needed. Create a root-level `.env` only
if it does not already exist:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

If you use PostgreSQL, put its URL in that root `.env` file:

```dotenv
DATABASE_URL=postgresql+psycopg2://username:URL_ENCODED_PASSWORD@localhost:5432/promoalign
```

URL-encode special characters in the password. `.env` is ignored by Git; do not
put credentials in Python, frontend files, or a committed file.

## Run locally (Windows PowerShell)

From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt -r ai_engine\requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
uvicorn backend.main:app --reload
```

The backend creates the database tables, imports the CSV data, initializes the
sales model, and prepares promotion recommendations at startup. The AI engine
reads datasets from `data/retail_ai_hackathon_dataset/`. Initial startup can take
a minute or two while these are prepared; wait for Uvicorn's “Application
startup complete” message before opening the frontend.

In a second terminal:

```powershell
Set-Location frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal (normally http://localhost:5173).
The backend API is at http://localhost:8000 and interactive API docs are at
http://localhost:8000/docs. The frontend defaults to that backend URL; override it
with `VITE_API_BASE_URL` if needed.

## AI API endpoints

- `GET /api/customers` — RFM-driven customer segment aggregates
- `GET /api/customers/{customer_id}` — an individual customer's RFM profile
- `GET /api/inventory` — current stock, demand, days remaining, and status
- `GET /api/recommendations` — margin-checked personalized promotion proposals
- `GET /api/recommendations/products?customer_id=C00001` — content-based products
- `GET /api/recommendations/purchase-probability?customer_id=C00001&product_id=P0001`
- `GET /api/recommendations/model` — training status, split sizes, and evaluation
- `POST /api/recommendations/{recommendation_id}/approve|reject` — save decisions

The product and inventory endpoints are read-only. Adding or editing catalog
products is not currently supported.
