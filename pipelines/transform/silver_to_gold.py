"""FINAL FIX with numpy array handling."""

import sys
from pathlib import Path
from datetime import datetime
import pandas as pd
import numpy as np
import json
import re

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

def extract_authority_name_final(authority_value):
    """Extract authority name from ANY format - FINAL VERSION."""
    if pd.isna(authority_value):
        return None
    
    if isinstance(authority_value, np.ndarray):
        if authority_value.size == 0:
            return None
        authority_value = str(authority_value[0])
    
    if isinstance(authority_value, str) and not authority_value.startswith('{'):
        return authority_value
    
   
    auth_str = str(authority_value)
    
    if auth_str.startswith('{'):
        try:
            clean_str = auth_str.strip()
            
            json_str = clean_str.replace("'", '"')
            json_str = re.sub(r'(\s*)(\w+)(\s*):', r'\1"\2"\3:', json_str)
            json_str = re.sub(r',\s*}', '}', json_str)
            json_str = re.sub(r',\s*]', ']', json_str)
            
            data = json.loads(json_str)
            
            if isinstance(data, dict):
                language_keys = ['eng', 'en', 'english', 'deu', 'de', 'german', 
                               'por', 'pt', 'portuguese', 'swe', 'sv', 'swedish',
                               'fra', 'fr', 'french', 'spa', 'es', 'spanish']
                
                for lang in language_keys:
                    if lang in data and data[lang]:
                        value = data[lang]
                        if isinstance(value, list) and len(value) > 0:
                            return str(value[0])
                        elif isinstance(value, str):
                            return value
                
                for key, value in data.items():
                    if value:
                        if isinstance(value, list) and len(value) > 0:
                            return str(value[0])
                        elif isinstance(value, str):
                            return value
            
            return auth_str
            
        except json.JSONDecodeError:
            matches = re.findall(r'[\'\"]([^\'\"]+)[\'\"]\s*:\s*\[\s*[\'\"]([^\'\"]+)[\'\"]', auth_str)
            if matches:
                return matches[0][1]
            
            match = re.search(r':\s*\[\s*[\'\"]([^\'\"]+)[\'\"]', auth_str)
            if match:
                return match.group(1)
            
            return auth_str.replace('{', '').replace('}', '').replace("'", '').replace('"', '').strip()
        except Exception:
            return auth_str
    
    return auth_str

def is_not_empty_array(value):
    """Check if a value is not an empty array."""
    if isinstance(value, np.ndarray):
        return value.size > 0
    elif isinstance(value, list):
        return len(value) > 0
    elif pd.isna(value):
        return False
    else:
        return True

def extract_first_from_list(item_list, extract_func):
    """Extract first item from list."""
    try:
        if isinstance(item_list, np.ndarray):
            if item_list.size == 0:
                return None
            first_item = item_list[0]
        elif isinstance(item_list, list) and len(item_list) > 0:
            first_item = item_list[0]
        else:
            return None
        
        return extract_func(first_item)
    except Exception:
        return None

def extract_cpv_code(cpv_value):
    """Extract CPV code from various formats."""
    if pd.isna(cpv_value) or (isinstance(cpv_value, np.ndarray) and cpv_value.size == 0):
        return None, None
    
    if isinstance(cpv_value, dict):
        code = cpv_value.get('code', '')
        description = cpv_value.get('description', '')
        return str(code) if code else None, str(description) if description else None
    
    cpv_str = str(cpv_value)
    
    match = re.search(r'(\d{8}(?:-\d)?)', cpv_str)
    if match:
        code = match.group(1)
        return code, f"CPV {code}"
    
    return cpv_str, f"CPV {cpv_str}"

def main():
    """Generate Gold layer analytics - FINAL FIX."""
    
    silver_path = project_root / "data/silver/tenders/all_sources.parquet"
    gold_catalog_path = project_root / "data/gold/opportunity_catalog/opportunities.parquet"
    gold_metrics_path = project_root / "data/gold/metrics/summary_stats.parquet"

    if not silver_path.exists():
        print(f"Error: Silver data not found: {silver_path}")
        sys.exit(1)

    print("=" * 80)
    print("GOLD LAYER GENERATION - FINAL FIX")
    print("=" * 80)
    
    print("Reading Silver layer...")
    df = pd.read_parquet(silver_path)
    print(f"Loaded {len(df)} tenders from Silver layer")
    
    # ========================================================================
    # CREATE OPPORTUNITY CATALOG
    # ========================================================================
    print("\n" + "=" * 80)
    print("STEP 1: CREATING OPPORTUNITY CATALOG")
    print("=" * 80)
    
    catalog_records = []
    
    for idx, row in df.iterrows():
        authority_value = None
        
        if 'contracting_authorities' in df.columns and is_not_empty_array(row.get('contracting_authorities')):
            authority_value = extract_first_from_list(
                row['contracting_authorities'], 
                extract_authority_name_final
            )
        
        if not authority_value and 'main_authority' in df.columns and is_not_empty_array(row.get('main_authority')):
            authority_value = extract_authority_name_final(row['main_authority'])
        
        contractor_value = None
        if 'contractors' in df.columns and is_not_empty_array(row.get('contractors')):
            contractor_value = extract_first_from_list(
                row['contractors'],
                extract_authority_name_final
            )
        
        cpv_code_value = None
        cpv_desc_value = None
        if 'cpv_codes' in df.columns and is_not_empty_array(row.get('cpv_codes')):
            cpv_code_value, cpv_desc_value = extract_first_from_list(
                row['cpv_codes'],
                extract_cpv_code
            )
        
        pub_date = None
        if 'publication_date' in df.columns and pd.notna(row.get('publication_date')):
            pub_date = pd.to_datetime(row['publication_date'], errors='coerce')
        elif 'extracted_at' in df.columns and pd.notna(row.get('extracted_at')):
            pub_date = pd.to_datetime(row['extracted_at'], errors='coerce')
        
        closing_date = None
        if 'closing_date' in df.columns and pd.notna(row.get('closing_date')):
            closing_date = pd.to_datetime(row['closing_date'], errors='coerce')
        
        record = {
            'source': row['source'],
            'source_id': row['source_id'],
            'contract_object': row['contract_object'],
            'procedure_type': row['procedure_type'],
            'contracting_authority': authority_value,
            'contractor': contractor_value,
            'cpv_code': cpv_code_value,
            'cpv_description': cpv_desc_value,
            'contract_price': row.get('contract_price'),
            'currency': row.get('currency', 'EUR'),
            'publication_date': pub_date,
            'state': row.get('state', 'Publicado'),
        }
        
        if 'execution_country' in df.columns and pd.notna(row.get('execution_country')):
            record['execution_location'] = row['execution_country']
        
        if 'source_url' in df.columns and pd.notna(row.get('source_url')):
            record['source_url'] = row['source_url']
        
        if closing_date:
            record['closing_date'] = closing_date
        
        catalog_records.append(record)
    
    catalog = pd.DataFrame(catalog_records)
    
    gold_catalog_path.parent.mkdir(parents=True, exist_ok=True)
    catalog.to_parquet(gold_catalog_path, index=False)
    
    print(f"✓ Saved opportunity catalog: {gold_catalog_path}")
    print(f"  Rows: {len(catalog)}")
    
    print(f"\n📋 Sample catalog entries:")
    for i in range(min(5, len(catalog))):
        row = catalog.iloc[i]
        price_str = '€{:,.2f}'.format(row['contract_price']) if pd.notna(row['contract_price']) else 'N/A'
        date_str = row['publication_date'].date() if pd.notna(row['publication_date']) else 'N/A'
        authority = str(row['contracting_authority'])[:50] if pd.notna(row['contracting_authority']) else 'N/A'
        
        print(f"\n{i+1}. {row['contract_object'][:50]}...")
        print(f"   Source: {row['source']}")
        print(f"   Authority: {authority}")
        print(f"   Price: {price_str}")
        print(f"   Date: {date_str}")
        print(f"   Procedure: {row['procedure_type']}")
    
    # ========================================================================
    # GENERATE METRICS
    # ========================================================================
    print("\n" + "=" * 80)
    print("STEP 2: GENERATING METRICS")
    print("=" * 80)
    
    metrics = []
    
    total_tenders = len(catalog)
    tenders_with_price = catalog['contract_price'].notna().sum()
    total_value = catalog['contract_price'].sum()
    avg_value = catalog['contract_price'].mean() if tenders_with_price > 0 else 0
    
    metrics.append({
        'metric_category': 'overall',
        'metric_name': 'total_tenders',
        'metric_value': float(total_tenders),
        'unit': 'count',
    })
    
    metrics.append({
        'metric_category': 'overall',
        'metric_name': 'tenders_with_price',
        'metric_value': float(tenders_with_price),
        'unit': 'count',
    })
    
    metrics.append({
        'metric_category': 'overall',
        'metric_name': 'total_value',
        'metric_value': float(total_value),
        'unit': 'EUR',
    })
    
    metrics.append({
        'metric_category': 'overall',
        'metric_name': 'average_value',
        'metric_value': float(avg_value),
        'unit': 'EUR',
    })
    
    if 'procedure_type' in catalog.columns:
        proc_counts = catalog['procedure_type'].value_counts()
        for proc_type, count in proc_counts.items():
            metrics.append({
                'metric_category': 'by_procedure_type',
                'metric_name': str(proc_type),
                'metric_value': float(count),
                'unit': 'count',
            })
    
    if 'contracting_authority' in catalog.columns:
        valid_auths = catalog['contracting_authority'].dropna()
        if len(valid_auths) > 0:
            top_auths = valid_auths.value_counts().head(5)
            for auth, count in top_auths.items():
                metrics.append({
                    'metric_category': 'top_authorities',
                    'metric_name': str(auth),
                    'metric_value': float(count),
                    'unit': 'count',
                })
    
    if 'contracting_authority' in catalog.columns and 'contract_price' in catalog.columns:
        auth_values = catalog.groupby('contracting_authority')['contract_price'].sum()
        auth_values = auth_values.sort_values(ascending=False)
        for auth, value in auth_values.head(5).items():
            if value > 0:
                metrics.append({
                    'metric_category': 'top_authorities_value',
                    'metric_name': str(auth),
                    'metric_value': float(value),
                    'unit': 'EUR',
                })
    
    if 'cpv_code' in catalog.columns:
        cpv_counts = catalog['cpv_code'].value_counts().head(5)
        for cpv, count in cpv_counts.items():
            if cpv and pd.notna(cpv):
                metrics.append({
                    'metric_category': 'top_cpv_codes',
                    'metric_name': str(cpv),
                    'metric_value': float(count),
                    'unit': 'count',
                })
    
    if 'publication_date' in catalog.columns:
        catalog['publication_month'] = catalog['publication_date'].dt.to_period('M')
        monthly_counts = catalog['publication_month'].value_counts().sort_index()
        for month, count in monthly_counts.items():
            month_str = str(month)
            metrics.append({
                'metric_category': 'by_month',
                'metric_name': month_str,
                'metric_value': float(count),
                'unit': 'count',
            })
    
    for source, count in catalog['source'].value_counts().items():
        metrics.append({
            'metric_category': 'by_source',
            'metric_name': f'{source}_count',
            'metric_value': float(count),
            'unit': 'count',
        })
    
    metrics_df = pd.DataFrame(metrics)
    metrics_df['generated_at'] = datetime.now()
    
    gold_metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_df.to_parquet(gold_metrics_path, index=False)
    
    print(f"✓ Saved metrics: {gold_metrics_path}")
    print(f"  Total metrics: {len(metrics_df)}")
    
    # ========================================================================
    # SUMMARY
    # ========================================================================
    print("\n" + "=" * 80)
    print("GOLD LAYER GENERATION COMPLETE")
    print("=" * 80)
    
    print(f"\n📊 Key Statistics:")
    print(f"  • Total tenders: {total_tenders}")
    print(f"  • Tenders with price: {tenders_with_price}")
    print(f"  • Total value: €{total_value:,.2f}")
    print(f"  • Average value: €{avg_value:,.2f}")
    
    print(f"\n🏢 Top Authorities:")
    if 'contracting_authority' in catalog.columns:
        top_auths = catalog['contracting_authority'].value_counts().head(3)
        for auth, count in top_auths.items():
            print(f"  • {str(auth)[:40]}...: {count} tenders")
    
    print(f"\n✅ Files saved:")
    print(f"  • Catalog: {gold_catalog_path}")
    print(f"  • Metrics: {gold_metrics_path}")

if __name__ == "__main__":
    main()