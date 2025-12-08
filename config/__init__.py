"""Configuration package"""

from .settings import (
    PROJECT_ROOT,
    DATA_DIR,
    BRONZE_DIR,
    SILVER_DIR,
    GOLD_DIR,
    DATA_SOURCES,
    SCRAPING_CONFIG,
    FILE_FORMATS,
    ensure_directories,
)

__all__ = [
    "PROJECT_ROOT",
    "DATA_DIR",
    "BRONZE_DIR",
    "SILVER_DIR",
    "GOLD_DIR",
    "DATA_SOURCES",
    "SCRAPING_CONFIG",
    "FILE_FORMATS",
    "ensure_directories",
]
