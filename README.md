# Projeto2-SOD: E-Procurement Data Pipeline

A medallion architecture-based data pipeline for aggregating and analyzing public procurement tenders from Portuguese and European platforms.

## Project Structure

```
projeto2-sod/
├── data/                # Data storage (medallion architecture)
│   ├── bronze/          # Raw data (CSV files from BASE.gov.pt)
│   ├── silver/          # Cleaned Parquet files
│   └── gold/            # Analytics-ready datasets (future)
├── src/                 # Source code
│   ├── models/          # Data models (Tender, Entity, etc.)
│   └── utils/           # Utility functions
├── pipelines/           # Data transformation pipelines
│   └── transform/       # Bronze → Silver transformations
├── examples/            # Example scripts for testing
├── config/              # Configuration files
├── dremio/              # Dremio configuration
└── docs/                # Documentation
```

## UV
This project uses for environment and dependency management.
You should install [UV](https://docs.astral.sh/uv/getting-started/installation/) first.

## Quick Start

### 1. Install dependencies
```bash
uv sync
```

### 2. Get data from BASE.gov.pt
- Download CSV from https://www.base.gov.pt/
- Save to `data/bronze/csv/base/contratos.csv`

### 3. Convert Bronze → Silver (CSV to Parquet)
```bash
uv run python pipelines/transform/bronze_to_silver.py
```

This creates: `data/silver/tenders/base_tenders.parquet`

### 4. Generate Gold Layer (analytics)
```bash
uv run python pipelines/transform/silver_to_gold.py
```

This creates:
- `data/gold/opportunity_catalog/opportunities.parquet` - All opportunities
- `data/gold/metrics/summary_stats.parquet` - Summary metrics

### 5. View analytics

**Option A: Dashboard (Streamlit)**

```bash
uv run streamlit run dashboard/app.py
```

Open browser: **http://localhost:8501**

Features:
- Interactive filters (procedure type, minimum price)
- Key metrics (total tenders, total/average/max value)
- Charts: procedure types, contracting authorities, monthly trends, price distribution
- Top CPV codes and recent high-value tenders

**Option B: Run Pipeline**

```bash
chmod +x run_pipeline.sh
./run_pipeline.sh
```

## Data Model

The project uses a unified `Tender` data model ([src/models/tender.py](src/models/tender.py)) that consolidates data from multiple sources:

- **50+ fields** covering procurement details, entities, financials, timeline, location, and legal information
- **Pydantic validation** for data quality and type safety
- **Multi-source support**: BASE.gov.pt, VORTAL, EU TED, and partner data
- **Deduplication ready** with confidence scoring

### Example Usage

```python
from src.models import Tender, TenderSource, Entity, CPVCode, ProcedureType

# Programmatic usage
tender = Tender(
    source=TenderSource.BASE,
    source_id="AD_02_2025",
    contract_object="Aquisição de bens",
    procedure_type=ProcedureType.AJUSTE_DIRETO_REGIME_GERAL,
    # ... more fields
)
```

See [pipelines/transform/bronze_to_silver.py](pipelines/transform/bronze_to_silver.py) for complete parsing implementation.

## Dremio Setup (SQL Queries)

### Start Dremio with Docker

**Prerequisites**: Docker Desktop must be running

```bash
# Start Dremio
docker compose up -d

# Check if running
docker ps
```

Open browser: **http://localhost:9047**

### First Time Setup

1. Create admin account (username: `admin`)
2. Add Data Source:
   - Click **"+ Add Source"**
   - Select **"NAS"**
   - Name: `procurement_data`
   - Mount Path: `/data`
   - Save
3. Navigate to the data procurement_data.gold.opportunity_catalog.opportunities.parquet, select parquet format and save.

### Query Your Data

```sql
-- Query Gold opportunities
SELECT
    contracting_authority,
    COUNT(*) as total_tenders,
    SUM(contract_price) as total_value
FROM procurement_data.gold.opportunity_catalog."opportunities.parquet"
WHERE contract_price IS NOT NULL
GROUP BY contracting_authority
ORDER BY total_value DESC
LIMIT 10
```

```sql
-- Query Silver tenders (high value contracts)
SELECT
    contract_object,
    CAST(contract_price AS DOUBLE) as contract_price,
    publication_date
FROM procurement_data.silver.tenders."base_tenders.parquet"
WHERE CAST(contract_price AS DOUBLE) > 100000
ORDER BY publication_date DESC
LIMIT 20
```

### Stop Dremio

```bash
docker compose down
```

## Development

See [docs/SETUP.md](docs/SETUP.md) for detailed setup instructions.

See [CLAUDE.md](CLAUDE.md) for architecture details and development guidance.