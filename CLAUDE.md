# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is the HW02.2 E-Procurement project for the SOD (Sistemas de Organização de Dados) course. The project implements a data pipeline to collect, process, and analyze public procurement tenders from multiple Portuguese and European platforms.

### Business Context

**Goal**: Help suppliers identify relevant public procurement tenders by aggregating and curating tender data from multiple sources.

**Data Sources**:
- Portuguese portals: BASE, VORTAL GOV, AcinGov, AnoGov, ComprasPT
- European portals: EU Tenders (TED), Open Tender France, AMT
- Data formats: APIs (JSON/CSV), HTML scraping, PDF documents, Parquet files from partner teams

**End Users**: Suppliers searching for contracting opportunities through dashboards or natural language queries, receiving daily lists of relevant tenders.

## Architecture: Medallion Pattern

The project follows the Medallion Architecture (Bronze → Silver → Gold) for data lakehouse organization:

### Bronze Layer (Raw Data)
**Location**: [data/bronze/](data/bronze/)

Stores unprocessed data exactly as received from sources:
- `api/platform_X/`, `api/platform_Y/` - JSON, CSV from APIs
- `html/platform_X/`, `html/platform_Y/` - Scraped HTML pages
- `pdf/tenders/` - PDF tender documents
- `partner_data/tenders/` - Parquet files from other teams
- `text_raw/pdf_text/` - Unprocessed text extracted from PDFs

### Silver Layer (Structured Data)
**Location**: [data/silver/](data/silver/)

Cleaned, validated, and structured data:
- `tenders/entities/` - Structured tenders data (can use database instead)
- `pdf_processed/extracted_structure/` - Structured data from PDFs
- `pdf_processed/clean_text/` - Cleaned text content
- `deduplicated/tenders/` - Deduplicated tenders with evolving schema

### Gold Layer (Analytics-Ready)
**Location**: [data/gold/](data/gold/)

Business-level aggregations and derived datasets:
- `opportunity_catalog/` - All contracting opportunities
- `company_recommendations/` - Matching between opportunities and companies
- `dashboards/NLP/` - NLP analysis outputs
- `metrics/` - Business metrics

## Pipeline Structure

**Location**: [src/](src/) and [pipelines/](pipelines/)

### Source Parsers
**Location**: [src/parsers/](src/parsers/)

Each data source has a dedicated parser that converts raw data (Bronze) into the unified `Tender` model:
- `base_parser.py` - BASE.gov.pt (Portuguese CSV)
- `_parser_template.py` - Template for adding new sources

**To add a new source**:
1. Copy `_parser_template.py` to `your_source_parser.py`
2. Implement `parse_YOUR_SOURCE()` and `map_procedure_type()`
3. Add source to `TenderSource` enum in [src/models/enums.py](src/models/enums.py)
4. Register in [src/parsers/__init__.py](src/parsers/__init__.py)
5. Uncomment template code in [pipelines/transform/bronze_to_silver.py](pipelines/transform/bronze_to_silver.py)

### Pipeline Execution
**Location**: [pipelines/transform/](pipelines/transform/)

- `bronze_to_silver.py` - Multi-source orchestrator that collects from all parsers
- `silver_to_gold.py` - Generates analytics (opportunity catalog, metrics)

Additional pipeline categories:
- `pipelines/matching/tenders/` - Match same tender from different sources
- `pipelines/matching/tenders_entities/` - Entity matching algorithms

## Key Technologies

- **Python 3.13**: Required runtime (see [.python-version](.python-version))
- **uv**: Fast Python package manager for dependency management
- **Dremio**: Cloud data lake engine for querying and federation
- **Parquet**: Primary format for structured data storage

## Development Setup

### Initial Setup

Install uv package manager:
```bash
# Linux/macOS
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Sync dependencies:
```bash
uv sync
```

### Common Commands

**Add dependencies**:
```bash
uv add <package-name>
```

**Update dependencies**:
```bash
uv sync --upgrade
```

**Run the main script**:
```bash
uv run python main.py
```

## Dremio Integration

Dremio configuration should be placed in `dremio/` directory:
- `spaces/` - Virtual datasets and views
- `reflections/` - Acceleration structures
- `config/` - Source definitions (data lake, databases, APIs)
- `governance/` - RBAC (role-based access control) policies

## Data Processing Considerations

### Deduplication
Same tenders may appear across multiple platforms. Implement matching logic in `pipelines/matching/tenders/` to identify duplicates across sources.

### Schema Evolution
The tender schema evolves as new platforms are added. Store evolving schemas in `data/silver/deduplicated/tenders/`.

### Entity Matching
Match tenders to entities (companies, categories) using algorithms in `pipelines/matching/tenders_entities/`.

## Documentation

Reference the assignment specification in [HW02.pdf](HW02.pdf) for detailed project requirements (see HW02.2 E-Procurement section).
