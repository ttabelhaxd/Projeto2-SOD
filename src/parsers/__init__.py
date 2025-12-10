
"""Source-specific parsers for converting raw data to Tender model."""

from .base_parser import parse_base_csv
from .ted_parser import parse_ted_json, parse_ted_bulk_files
from .partner_parser import parse_partner_parquet, parse_all_partner_files
from .html_parser import parse_base_html, parse_html_csv, parse_all_html_files
from .pdf_parser import parse_pdf, parse_all_pdf_files

__all__ = [
    "parse_base_csv", 
    "parse_ted_json", 
    "parse_ted_bulk_files",
    "parse_partner_parquet",
    "parse_all_partner_files",
    "parse_base_html",
    "parse_html_csv", 
    "parse_all_html_files",
    "parse_pdf",
    "parse_all_pdf_files",
]
