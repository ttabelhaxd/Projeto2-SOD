"""Multi-source data pipeline: Bronze → Silver layer.

Orchestrates parsing from all data sources and outputs unified Parquet.

Supported sources:
- BASE.gov.pt (Portuguese procurement platform)

Future sources:
- EU TED
- VORTAL
- France Open Tender
- Partner teams

Usage:
    uv run python pipelines/transform/bronze_to_silver.py
"""

import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.models import Tender
from src.parsers import parse_base_csv


def collect_all_tenders() -> list[Tender]:
    """Collect tenders from all available sources.

    Returns:
        List of all tenders from all sources combined
    """
    all_tenders = []

    # Source 1: BASE.gov.pt (Portuguese)
    base_path = project_root / "data/bronze/csv/base/contratos.csv"
    if base_path.exists():
        print("=" * 80)
        print("Source: BASE.gov.pt")
        print("=" * 80)
        try:
            base_tenders = parse_base_csv(base_path)
            all_tenders.extend(base_tenders)
            print(f"✓ Loaded {len(base_tenders)} tenders from BASE.gov.pt")
        except Exception as e:
            print(f"✗ Error loading BASE.gov.pt: {e}")
    else:
        print(f"⊘ Skipping BASE.gov.pt (file not found: {base_path})")

    # Future sources - uncomment when parsers are implemented:

    # # Source 2: EU TED (European)
    # ted_path = project_root / "data/bronze/json/ted/notices.json"
    # if ted_path.exists():
    #     print("\n" + "=" * 80)
    #     print("Source: EU TED")
    #     print("=" * 80)
    #     from src.parsers.ted_parser import parse_ted_json
    #     ted_tenders = parse_ted_json(ted_path)
    #     all_tenders.extend(ted_tenders)
    #     print(f"✓ Loaded {len(ted_tenders)} tenders from EU TED")

    # # Source 3: VORTAL (Portuguese)
    # vortal_path = project_root / "data/bronze/html/vortal"
    # if vortal_path.exists():
    #     print("\n" + "=" * 80)
    #     print("Source: VORTAL")
    #     print("=" * 80)
    #     from src.parsers.vortal_parser import parse_vortal_html
    #     vortal_tenders = parse_vortal_html(vortal_path)
    #     all_tenders.extend(vortal_tenders)
    #     print(f"✓ Loaded {len(vortal_tenders)} tenders from VORTAL")

    # # Source 4: Partner team data
    # partner_path = project_root / "data/bronze/parquet/partner/tenders.parquet"
    # if partner_path.exists():
    #     print("\n" + "=" * 80)
    #     print("Source: Partner Team")
    #     print("=" * 80)
    #     from src.parsers.partner_parser import parse_partner_parquet
    #     partner_tenders = parse_partner_parquet(partner_path)
    #     all_tenders.extend(partner_tenders)
    #     print(f"✓ Loaded {len(partner_tenders)} tenders from Partner Team")

    return all_tenders


def save_to_parquet(tenders: list[Tender], output_path: Path) -> None:
    """Save tenders to Parquet file.

    Args:
        tenders: List of Tender objects
        output_path: Path to output Parquet file
    """
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq

        # Convert to Parquet-friendly format
        records = [t.to_parquet_dict() for t in tenders]

        # Create PyArrow table
        table = pa.Table.from_pylist(records)

        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Write Parquet
        pq.write_table(table, output_path, compression="snappy")

        print(f"\n✓ Saved to: {output_path}")
        print(f"  File size: {output_path.stat().st_size / 1024:.1f} KB")
        print(f"  Total rows: {len(tenders)}")

    except ImportError:
        print("\nError: pyarrow not installed. Installing...")
        import subprocess

        subprocess.run(["uv", "add", "pyarrow"])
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
        print("  - data/bronze/json/ted/ (EU TED)")
        print("  - data/bronze/html/vortal/ (VORTAL)")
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
        source_file = project_root / f"data/silver/tenders/{source.lower().replace('.', '_').replace(' ', '_')}_tenders.parquet"
        save_to_parquet(source_tenders, source_file)

    print("\n" + "=" * 80)
    print("PIPELINE COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()
