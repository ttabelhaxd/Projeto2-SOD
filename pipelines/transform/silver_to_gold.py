"""Generate Gold layer analytics from Silver tenders.

Creates:
- opportunity_catalog: All active opportunities with key info
- metrics: Summary statistics (by month, authority, CPV, etc.)

Usage:
    uv run python pipelines/analytics/generate_gold_layer.py
"""

import sys
from pathlib import Path
from datetime import datetime

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))


def main():
    """Generate Gold layer analytics."""
    try:
        import pandas as pd
        import pyarrow.parquet as pq
    except ImportError:
        print("Error: pandas and pyarrow required")
        sys.exit(1)

    # Paths - use unified all_sources file
    silver_path = project_root / "data/silver/tenders/all_sources.parquet"
    gold_catalog_path = project_root / "data/gold/opportunity_catalog/opportunities.parquet"
    gold_metrics_path = project_root / "data/gold/metrics/summary_stats.parquet"

    if not silver_path.exists():
        # Fallback to old BASE-only file
        silver_path = project_root / "data/silver/tenders/base_tenders.parquet"
        if not silver_path.exists():
            print(f"Error: Silver data not found")
            print("Run: uv run python pipelines/transform/bronze_to_silver.py")
            sys.exit(1)

    print("Reading Silver layer...")
    df = pd.read_parquet(silver_path)
    print(f"Loaded {len(df)} tenders\n")

    # ========================================================================
    # 1. OPPORTUNITY CATALOG - Active opportunities with essential info
    # ========================================================================
    print("=" * 80)
    print("Creating Opportunity Catalog...")
    print("=" * 80)

    # Extract first authority and contractor names (simplify nested lists)
    df['main_authority'] = df['contracting_authorities'].apply(
        lambda x: x[0]['name'] if x and len(x) > 0 else None
    )
    df['main_contractor'] = df['contractors'].apply(
        lambda x: x[0]['name'] if x and len(x) > 0 else None
    )
    df['main_cpv_code'] = df['cpv_codes'].apply(
        lambda x: x[0]['code'] if x and len(x) > 0 else None
    )
    df['main_cpv_description'] = df['cpv_codes'].apply(
        lambda x: x[0]['description'] if x and len(x) > 0 else None
    )

    # Convert prices to float
    df['contract_price_float'] = df['contract_price'].apply(
        lambda x: float(x) if pd.notna(x) else None
    )

    # Opportunity catalog: key fields only
    catalog = df[[
        'source',
        'source_id',
        'contract_object',
        'procedure_type',
        'main_authority',
        'main_contractor',
        'main_cpv_code',
        'main_cpv_description',
        'contract_price_float',
        'currency',
        'publication_date',
        'contract_date',
        'execution_location',
        'state',
    ]].copy()

    catalog.rename(columns={
        'contract_price_float': 'contract_price',
        'main_authority': 'contracting_authority',
        'main_contractor': 'contractor',
        'main_cpv_code': 'cpv_code',
        'main_cpv_description': 'cpv_description',
    }, inplace=True)

    # Save catalog
    gold_catalog_path.parent.mkdir(parents=True, exist_ok=True)
    catalog.to_parquet(gold_catalog_path, index=False)
    print(f"✓ Saved opportunity catalog: {gold_catalog_path}")
    print(f"  Rows: {len(catalog)}")
    print(f"  Size: {gold_catalog_path.stat().st_size / 1024:.1f} KB\n")

    # ========================================================================
    # 2. METRICS - Summary statistics
    # ========================================================================
    print("=" * 80)
    print("Generating Metrics...")
    print("=" * 80)

    metrics = []

    # Overall stats
    metrics.append({
        'metric_category': 'overall',
        'metric_name': 'total_tenders',
        'metric_value': len(df),
        'unit': 'count',
    })
    metrics.append({
        'metric_category': 'overall',
        'metric_name': 'total_value',
        'metric_value': df['contract_price_float'].sum(),
        'unit': 'EUR',
    })
    metrics.append({
        'metric_category': 'overall',
        'metric_name': 'average_value',
        'metric_value': df['contract_price_float'].mean(),
        'unit': 'EUR',
    })

    # By procedure type
    by_procedure = df.groupby('procedure_type').agg({
        'contract_price_float': ['count', 'sum', 'mean']
    }).reset_index()
    by_procedure.columns = ['procedure_type', 'count', 'total_value', 'avg_value']

    for _, row in by_procedure.iterrows():
        metrics.append({
            'metric_category': 'by_procedure_type',
            'metric_name': row['procedure_type'],
            'metric_value': row['count'],
            'unit': 'count',
        })
        metrics.append({
            'metric_category': 'by_procedure_type_value',
            'metric_name': row['procedure_type'],
            'metric_value': row['total_value'],
            'unit': 'EUR',
        })

    # By contracting authority (top 10)
    by_authority = df.groupby('main_authority').agg({
        'contract_price_float': ['count', 'sum']
    }).reset_index()
    by_authority.columns = ['authority', 'count', 'total_value']
    by_authority = by_authority.sort_values('total_value', ascending=False).head(10)

    for _, row in by_authority.iterrows():
        if pd.notna(row['authority']):
            metrics.append({
                'metric_category': 'top_authorities',
                'metric_name': row['authority'],
                'metric_value': row['count'],
                'unit': 'count',
            })
            metrics.append({
                'metric_category': 'top_authorities_value',
                'metric_name': row['authority'],
                'metric_value': row['total_value'],
                'unit': 'EUR',
            })

    # By month (if publication_date available)
    df['publication_month'] = pd.to_datetime(df['publication_date'], errors='coerce').dt.to_period('M')
    by_month = df.groupby('publication_month').agg({
        'contract_price_float': ['count', 'sum']
    }).reset_index()
    by_month.columns = ['month', 'count', 'total_value']

    for _, row in by_month.iterrows():
        if pd.notna(row['month']):
            month_str = str(row['month'])
            metrics.append({
                'metric_category': 'by_month',
                'metric_name': month_str,
                'metric_value': row['count'],
                'unit': 'count',
            })
            metrics.append({
                'metric_category': 'by_month_value',
                'metric_name': month_str,
                'metric_value': row['total_value'],
                'unit': 'EUR',
            })

    # By CPV code (top 10)
    by_cpv = df.groupby('main_cpv_code').agg({
        'contract_price_float': ['count', 'sum'],
        'main_cpv_description': 'first'
    }).reset_index()
    by_cpv.columns = ['cpv_code', 'count', 'total_value', 'description']
    by_cpv = by_cpv.sort_values('count', ascending=False).head(10)

    for _, row in by_cpv.iterrows():
        if pd.notna(row['cpv_code']):
            metrics.append({
                'metric_category': 'top_cpv_codes',
                'metric_name': f"{row['cpv_code']} - {row['description']}",
                'metric_value': row['count'],
                'unit': 'count',
            })

    # Create metrics dataframe
    metrics_df = pd.DataFrame(metrics)
    metrics_df['generated_at'] = datetime.now()

    # Save metrics
    gold_metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_df.to_parquet(gold_metrics_path, index=False)
    print(f"✓ Saved metrics: {gold_metrics_path}")
    print(f"  Metrics: {len(metrics_df)}")
    print(f"  Size: {gold_metrics_path.stat().st_size / 1024:.1f} KB\n")

    # ========================================================================
    # Summary
    # ========================================================================
    print("=" * 80)
    print("Gold Layer Summary")
    print("=" * 80)
    print(f"Opportunity Catalog: {len(catalog)} opportunities")
    print(f"Metrics Generated: {len(metrics_df)} metrics")
    print("\nKey Insights:")
    print(f"  Total Tenders: {len(df)}")
    print(f"  Total Value: €{df['contract_price_float'].sum():,.2f}")
    print(f"  Average Value: €{df['contract_price_float'].mean():,.2f}")
    print(f"  Top Authority: {by_authority.iloc[0]['authority']} ({by_authority.iloc[0]['count']} tenders)")
    print(f"  Most Common Procedure: {by_procedure.sort_values('count', ascending=False).iloc[0]['procedure_type']}")


if __name__ == "__main__":
    main()
