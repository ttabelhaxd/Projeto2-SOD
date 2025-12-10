
"""Multi-source data pipeline: Bronze → Silver layer.

Orchestrates parsing from all data sources and outputs unified Parquet.

Supported sources:
- BASE.gov.pt (Portuguese procurement platform) - CSV
- EU TED (European Tenders) - JSON API
- HTML scraped data - HTML/CSV files
- Partner data - Parquet files

Usage:
    uv run python pipelines/transform/bronze_to_silver.py
"""

import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.models import Tender
from src.parsers import (
    parse_base_csv,
    parse_ted_json,
    parse_ted_bulk_files,
    parse_partner_parquet,
    parse_all_partner_files,
    parse_all_html_files,
    parse_all_pdf_files,
)


def collect_all_tenders() -> list[Tender]:
    """Collect tenders from all available sources.

    Returns:
        List of all tenders from all sources combined
    """
    all_tenders = []

    # Source 1: BASE.gov.pt (Portuguese CSV)
    base_path = project_root / "data/bronze/csv/base/contratos.csv"
    if base_path.exists():
        print("=" * 80)
        print("Source: BASE.gov.pt (CSV)")
        print("=" * 80)
        try:
            base_tenders = parse_base_csv(base_path)
            all_tenders.extend(base_tenders)
            print(f"✓ Loaded {len(base_tenders)} tenders from BASE.gov.pt CSV")
        except Exception as e:
            print(f"✗ Error loading BASE.gov.pt CSV: {e}")
    else:
        print(f"⊘ Skipping BASE.gov.pt CSV (file not found: {base_path})")

    # Source 2: EU TED (European Tenders API)
    ted_dir = project_root / "data/bronze/api/platform_ted"
    if ted_dir.exists():
        print("\n" + "=" * 80)
        print("Source: EU TED (API JSON)")
        print("=" * 80)
        try:
            # Try to parse all TED JSON files
            ted_tenders = parse_ted_bulk_files(ted_dir)
            all_tenders.extend(ted_tenders)
            print(f"✓ Loaded {len(ted_tenders)} tenders from EU TED API")
            
            # Also check for individual JSON files
            json_files = list(ted_dir.rglob("*.json"))
            print(f"  Found {len(json_files)} JSON files in {ted_dir}")
            
        except Exception as e:
            print(f"✗ Error loading EU TED data: {e}")
    else:
        print(f"⊘ Skipping EU TED (directory not found: {ted_dir})")
        print("  Run: uv run python pipelines/ingestion/ingest_all_sources.py")

    # Source 3: HTML scraped data
    html_dir = project_root / "data/bronze/html"
    if html_dir.exists():
        print("\n" + "=" * 80)
        print("Source: HTML Scraped Data")
        print("=" * 80)
        try:
            html_tenders = parse_all_html_files(html_dir)
            all_tenders.extend(html_tenders)
            print(f"✓ Loaded {len(html_tenders)} tenders from HTML scraped data")
            
            # Show breakdown by platform
            base_html_dir = html_dir / "platform_base"
            if base_html_dir.exists():
                base_html_files = list(base_html_dir.rglob("*"))
                print(f"  BASE HTML files: {len([f for f in base_html_files if f.is_file()])}")
                
        except Exception as e:
            print(f"✗ Error loading HTML data: {e}")
    else:
        print(f"⊘ Skipping HTML data (directory not found: {html_dir})")

    # Source 4: Partner team data
    partner_dir = project_root / "data/bronze/partner_data/tenders"
    if partner_dir.exists():
        print("\n" + "=" * 80)
        print("Source: Partner Team Data")
        print("=" * 80)
        try:
            partner_tenders = parse_all_partner_files(partner_dir)
            all_tenders.extend(partner_tenders)
            print(f"✓ Loaded {len(partner_tenders)} tenders from Partner Team")
            
            # Show partner files
            parquet_files = list(partner_dir.rglob("*.parquet"))
            print(f"  Found {len(parquet_files)} Parquet files")
            
        except Exception as e:
            print(f"✗ Error loading Partner Team data: {e}")
    else:
        print(f"⊘ Skipping Partner Team data (directory not found: {partner_dir})")

    # Source 5: PDF Documents
    pdf_dir = project_root / "data/bronze/pdf"
    if pdf_dir.exists():
        print("\n" + "=" * 80)
        print("Source: PDF Documents")
        print("=" * 80)
        try:
            pdf_tenders = parse_all_pdf_files(pdf_dir)
            all_tenders.extend(pdf_tenders)
            print(f"✓ Loaded {len(pdf_tenders)} tenders from PDF documents")
            
            # Show PDF files
            pdf_files = list(pdf_dir.rglob("*.pdf"))
            print(f"  Found {len(pdf_files)} PDF files")
            
        except Exception as e:
            print(f"✗ Error loading PDF data: {e}")
    else:
        print(f"⊘ Skipping PDF documents (directory not found: {pdf_dir})")
        print("  Place PDF files in: data/bronze/pdf/")

    return all_tenders


def save_to_parquet(tenders: list[Tender], output_path: Path) -> None:
    """Save tenders to Parquet file.
    
    Uses pandas to handle schema differences between tenders.
    
    Args:
        tenders: List of Tender objects
        output_path: Path to output Parquet file
    """
    try:
        import pandas as pd
        import pyarrow as pa
        import pyarrow.parquet as pq

        # Convert to Parquet-friendly format
        records = [t.to_parquet_dict() for t in tenders]
        
        # Convert to pandas DataFrame - handles missing columns better
        df = pd.DataFrame(records)
        
        # Log what we're saving
        print(f"\nSaving {len(df)} tenders to {output_path.name}")
        print(f"Columns: {list(df.columns)}")
        
        if 'contract_price' in df.columns:
            non_null = df['contract_price'].notna().sum()
            print(f"Tenders with price: {non_null}/{len(df)}")
        
        # Convert to PyArrow table
        table = pa.Table.from_pandas(df)
        
        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Write Parquet
        pq.write_table(table, output_path, compression="snappy")

        print(f"✓ Saved to: {output_path}")
        print(f"  File size: {output_path.stat().st_size / 1024:.1f} KB")

    except ImportError:
        print("\nError: required packages not installed. Installing...")
        import subprocess
        subprocess.run(["uv", "add", "pyarrow", "pandas"])
        print("Please run the script again!")
        sys.exit(1)
def main():
    """Main pipeline execution."""
    print("=" * 80)
    print("BRONZE → SILVER PIPELINE")
    print("=" * 80)
    print("Collecting tenders from all sources...\n")

    # Collect from all sources
    all_tenders = collect_all_tenders()

    if not all_tenders:
        print("\n" + "=" * 80)
        print("No tenders found!")
        print("=" * 80)
        print("\nPlease add data files to:")
        print("  - data/bronze/csv/base/contratos.csv (BASE.gov.pt)")
        print("  - data/bronze/api/platform_ted/ (EU TED API - run ingestion first)")
        print("  - data/bronze/html/platform_base/ (HTML scraped data)")
        print("  - data/bronze/partner_data/tenders/ (Partner Parquet files)")
        print("\nOr run ingestion first:")
        print("  uv run python pipelines/ingestion/ingest_all_sources.py")
        sys.exit(1)

    # Summary
    print("\n" + "=" * 80)
    print("COLLECTION SUMMARY")
    print("=" * 80)
    print(f"Total tenders collected: {len(all_tenders)}")

    # Count by source
    from collections import Counter
    source_counts = Counter(t.source for t in all_tenders)
    for source, count in source_counts.items():
        print(f"  - {source}: {count} tenders")

    # Save to Silver layer
    print("\n" + "=" * 80)
    print("SAVING TO SILVER LAYER")
    print("=" * 80)

    # Option 1: Single file with all sources
    silver_path = project_root / "data/silver/tenders/all_sources.parquet"
    save_to_parquet(all_tenders, silver_path)

    # Option 2: Also save per-source files (useful for debugging)
    for source, count in source_counts.items():
        source_tenders = [t for t in all_tenders if t.source == source]
        
        # Create safe filename
        source_filename = str(source).lower()
        source_filename = source_filename.replace('.', '_').replace(' ', '_').replace('(', '').replace(')', '')
        
        source_file = project_root / f"data/silver/tenders/{source_filename}_tenders.parquet"
        save_to_parquet(source_tenders, source_file)

    print("\n" + "=" * 80)
    print("PIPELINE COMPLETE")
    print("=" * 80)
    print(f"Total tenders processed: {len(all_tenders)}")
    print(f"Output file: {silver_path}")
    print("\nNext steps:")
    print("  1. Generate Gold layer: uv run python pipelines/transform/silver_to_gold.py")
    print("  2. View dashboard: uv run streamlit run dashboard/app.py")


if __name__ == "__main__":
    main()
