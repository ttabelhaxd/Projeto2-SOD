"""Read and display Gold layer metrics.

Usage:
    uv run python examples/read_gold_metrics.py
"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def main():
    """Display Gold layer metrics."""
    try:
        import pandas as pd
    except ImportError:
        print("Error: pandas required")
        sys.exit(1)

    metrics_path = project_root / "data/gold/metrics/summary_stats.parquet"
    catalog_path = project_root / "data/gold/opportunity_catalog/opportunities.parquet"

    if not metrics_path.exists():
        print(f"Error: {metrics_path} not found")
        print("Run: uv run python pipelines/transform/silver_to_gold.py")
        return

    # Read metrics
    print("=" * 80)
    print("GOLD LAYER METRICS")
    print("=" * 80)

    metrics = pd.read_parquet(metrics_path)

    # Overall stats
    print("\n📊 OVERALL STATISTICS")
    print("-" * 80)
    overall = metrics[metrics['metric_category'] == 'overall']
    for _, row in overall.iterrows():
        value = row['metric_value']
        if row['unit'] == 'EUR':
            print(f"  {row['metric_name']}: €{value:,.2f}")
        else:
            print(f"  {row['metric_name']}: {value:,.0f}")

    # By procedure type
    print("\n📋 BY PROCEDURE TYPE")
    print("-" * 80)
    by_proc = metrics[metrics['metric_category'] == 'by_procedure_type'].sort_values('metric_value', ascending=False)
    for _, row in by_proc.iterrows():
        print(f"  {row['metric_name']}: {row['metric_value']:.0f} tenders")

    # Top authorities
    print("\n🏢 TOP 5 CONTRACTING AUTHORITIES (by count)")
    print("-" * 80)
    top_auth = metrics[metrics['metric_category'] == 'top_authorities'].sort_values('metric_value', ascending=False).head(5)
    for _, row in top_auth.iterrows():
        print(f"  {row['metric_name']}: {row['metric_value']:.0f} tenders")

    # Top authorities by value
    print("\n💰 TOP 5 CONTRACTING AUTHORITIES (by value)")
    print("-" * 80)
    top_auth_val = metrics[metrics['metric_category'] == 'top_authorities_value'].sort_values('metric_value', ascending=False).head(5)
    for _, row in top_auth_val.iterrows():
        print(f"  {row['metric_name']}: €{row['metric_value']:,.2f}")

    # Top CPV codes
    print("\n🏷️  TOP 5 CPV CODES")
    print("-" * 80)
    top_cpv = metrics[metrics['metric_category'] == 'top_cpv_codes'].sort_values('metric_value', ascending=False).head(5)
    for _, row in top_cpv.iterrows():
        print(f"  {row['metric_name']}: {row['metric_value']:.0f} tenders")

    # By month
    print("\n📅 BY MONTH")
    print("-" * 80)
    by_month = metrics[metrics['metric_category'] == 'by_month'].sort_values('metric_name')
    for _, row in by_month.iterrows():
        print(f"  {row['metric_name']}: {row['metric_value']:.0f} tenders")

    # Opportunity catalog
    if catalog_path.exists():
        print("\n" + "=" * 80)
        print("OPPORTUNITY CATALOG")
        print("=" * 80)
        catalog = pd.read_parquet(catalog_path)
        print(f"Total opportunities: {len(catalog)}")
        print(f"\nSample opportunity:")
        first = catalog.iloc[0]
        print(f"  Contract: {first['contract_object']}")
        print(f"  Authority: {first['contracting_authority']}")
        print(f"  Price: €{first['contract_price']:,.2f}" if pd.notna(first['contract_price']) else "  Price: N/A")
        print(f"  Date: {first['publication_date']}")


if __name__ == "__main__":
    main()
