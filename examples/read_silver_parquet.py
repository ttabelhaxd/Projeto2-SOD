"""Example: Read and analyze Silver layer Parquet data.

This shows how to query the clean tender data using pandas.

Usage:
    uv run python examples/read_silver_parquet.py
"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def main():
    """Read and analyze Silver Parquet file."""
    try:
        import pandas as pd
    except ImportError:
        print("Installing pandas...")
        import subprocess

        subprocess.run(["uv", "add", "pandas"])
        print("Please run the script again!")
        return

    parquet_path = project_root / "data/silver/tenders/base_tenders.parquet"

    if not parquet_path.exists():
        print(f"Error: {parquet_path} not found")
        print("Run: uv run python src/silver/base_to_parquet.py")
        return

    # Read Parquet
    print(f"Reading: {parquet_path}\n")
    df = pd.read_parquet(parquet_path)

    # Basic info
    print("=" * 80)
    print(f"Total tenders: {len(df)}")
    print("=" * 80)

    # Show columns
    print(f"\nColumns ({len(df.columns)}):")
    for col in df.columns:
        print(f"  - {col}")

    # Sample data
    print("\n" + "=" * 80)
    print("Sample Tender (first row):")
    print("=" * 80)
    first = df.iloc[0]
    print(f"Contract: {first['contract_object']}")
    print(f"Procedure: {first['procedure_type']}")

    # Handle price (might be string from JSON)
    price = first['contract_price']
    if pd.notna(price):
        try:
            price_val = float(price)
            print(f"Price: €{price_val:,.2f}")
        except (ValueError, TypeError):
            print(f"Price: {price}")
    else:
        print("Price: N/A")

    print(f"Date: {first['publication_date']}")
    print(f"Authority: {first['contracting_authorities'][0]['name'] if first['contracting_authorities'] else 'N/A'}")

    # Statistics
    print("\n" + "=" * 80)
    print("Statistics:")
    print("=" * 80)

    # Price stats
    prices = df['contract_price'].dropna().apply(lambda x: float(x) if x else 0)
    if len(prices) > 0:
        print(f"\nContract Prices ({len(prices)} tenders):")
        print(f"  Min: €{prices.min():,.2f}")
        print(f"  Max: €{prices.max():,.2f}")
        print(f"  Avg: €{prices.mean():,.2f}")
        print(f"  Total: €{prices.sum():,.2f}")

    # Top procedure types
    print("\nTop Procedure Types:")
    for proc, count in df['procedure_type'].value_counts().head(5).items():
        print(f"  {proc}: {count}")

    # Top authorities (first authority from list)
    print("\nTop 5 Contracting Authorities:")
    authorities = []
    for auths in df['contracting_authorities']:
        if auths and len(auths) > 0:
            authorities.append(auths[0]['name'])

    from collections import Counter
    for auth, count in Counter(authorities).most_common(5):
        print(f"  {auth}: {count}")

    print("\n" + "=" * 80)
    print("Example Queries You Can Run:")
    print("=" * 80)
    print("""
# Filter by price
expensive = df[df['contract_price'] > 1000000]

# Filter by authority
specific_authority = df[df['contracting_authorities'].apply(
    lambda x: any('INATEL' in a['name'] for a in x) if x else False
)]

# Group by procedure type
by_procedure = df.groupby('procedure_type')['contract_price'].sum()

# Export to CSV
df.to_csv('analysis.csv', index=False)
    """)


if __name__ == "__main__":
    main()
