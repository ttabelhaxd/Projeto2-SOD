"""Configuration settings for the E-Procurement pipeline"""

from pathlib import Path
from typing import Dict, Any
import os

# Project root directory
PROJECT_ROOT = Path(__file__).parent.parent

# Data directories
DATA_DIR = PROJECT_ROOT / "data"
BRONZE_DIR = DATA_DIR / "bronze"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"

# Bronze subdirectories
BRONZE_API_DIR = BRONZE_DIR / "api"
BRONZE_HTML_DIR = BRONZE_DIR / "html"
BRONZE_PDF_DIR = BRONZE_DIR / "pdf"
BRONZE_PARTNER_DIR = BRONZE_DIR / "partner_data"
BRONZE_TEXT_DIR = BRONZE_DIR / "text_raw"

# Silver subdirectories
SILVER_TENDERS_DIR = SILVER_DIR / "tenders"
SILVER_PDF_DIR = SILVER_DIR / "pdf_processed"
SILVER_DEDUP_DIR = SILVER_DIR / "deduplicated"

# Gold subdirectories
GOLD_CATALOG_DIR = GOLD_DIR / "opportunity_catalog"
GOLD_RECOMMENDATIONS_DIR = GOLD_DIR / "company_recommendations"
GOLD_DASHBOARDS_DIR = GOLD_DIR / "dashboards"
GOLD_METRICS_DIR = GOLD_DIR / "metrics"

# Logs directory
LOGS_DIR = PROJECT_ROOT / "logs"

# Data source configurations
DATA_SOURCES: Dict[str, Dict[str, Any]] = {
    "base": {
        "name": "Portal BASE",
        "url": "https://www.base.gov.pt/base4",
        "type": "web",
        "enabled": True,
        "api_endpoint": None,  # To be discovered
    },
    "vortal": {
        "name": "VORTAL GOV",
        "url": "https://www.vortal.biz/pt-pt/vortalgov/",
        "type": "web",
        "enabled": False,
    },
    "acingov": {
        "name": "AcinGov",
        "url": "https://www.acingov.pt/acingovprod/2/index.php/",
        "type": "web",
        "enabled": False,
    },
    "anogov": {
        "name": "AnoGov",
        "url": "https://anogov.com/home/en/homeenglish/",
        "type": "web",
        "enabled": False,
    },
    "compraspt": {
        "name": "ComprasPT",
        "url": "https://compraspt.com/home/",
        "type": "web",
        "enabled": False,
    },
    "ted": {
        "name": "EU Tenders (TED)",
        "url": "https://ted.europa.eu/en/",
        "type": "api",
        "enabled": False,
    },
    "opentender_fr": {
        "name": "Open Tender France",
        "url": "https://opentender.eu/fr/search/tender",
        "type": "web",
        "enabled": False,
    },
    "amf": {
        "name": "AMT France",
        "url": "https://www.amf-france.org/en/tenders",
        "type": "web",
        "enabled": False,
    },
}

# Scraping settings
SCRAPING_CONFIG = {
    "user_agent": "Mozilla/5.0 (compatible; EProcurementBot/1.0)",
    "request_delay": 1.0,  # seconds between requests
    "timeout": 30,  # request timeout in seconds
    "max_retries": 3,
}

# File format settings
FILE_FORMATS = {
    "bronze_api": "json",
    "bronze_html": "html",
    "silver": "parquet",
    "gold": "parquet",
}

# Environment-specific settings (can be overridden by environment variables)
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")


def ensure_directories():
    """Create all necessary directories if they don't exist"""
    directories = [
        DATA_DIR,
        BRONZE_DIR, BRONZE_API_DIR, BRONZE_HTML_DIR, BRONZE_PDF_DIR,
        BRONZE_PARTNER_DIR, BRONZE_TEXT_DIR,
        SILVER_DIR, SILVER_TENDERS_DIR, SILVER_PDF_DIR, SILVER_DEDUP_DIR,
        GOLD_DIR, GOLD_CATALOG_DIR, GOLD_RECOMMENDATIONS_DIR,
        GOLD_DASHBOARDS_DIR, GOLD_METRICS_DIR,
        LOGS_DIR,
    ]

    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)
