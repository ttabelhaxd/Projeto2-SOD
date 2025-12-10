"""Deduplicate tenders across different sources."""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import List, Dict
import sys

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

def deduplicate_tenders():
    """Main deduplication logic."""
    
    # Carregar dados da silver layer
    silver_path = project_root / "data/silver/tenders/all_sources.parquet"
    if not silver_path.exists():
        print("Erro: Silver data não encontrada")
        return
    
    df = pd.read_parquet(silver_path)
    print(f"Tenders antes da deduplicação: {len(df)}")
    
    # Criar chave única baseada em campos importantes
    df['dedupe_key'] = df.apply(
        lambda row: _create_dedupe_key(row), 
        axis=1
    )
    
    # Identificar duplicados
    duplicates = df[df.duplicated(subset=['dedupe_key'], keep='first')]
    
    if len(duplicates) > 0:
        print(f"Encontrados {len(duplicates)} duplicados potenciais")
        
        # Manter apenas o primeiro de cada grupo
        df_deduped = df.drop_duplicates(subset=['dedupe_key'], keep='first')
        
        # Salvar versão deduplicada
        deduped_path = project_root / "data/silver/tenders/deduplicated_tenders.parquet"
        df_deduped.to_parquet(deduped_path, index=False)
        
        print(f"Tenders após deduplicação: {len(df_deduped)}")
        print(f"Removidos: {len(df) - len(df_deduped)} duplicados")
        
        # Salvar relatório
        _save_deduplication_report(df, duplicates)
    else:
        print("Nenhum duplicado encontrado")

def _create_dedupe_key(row) -> str:
    """Create deduplication key from tender data."""
    key_parts = []
    
    # Usar título (primeiras 50 caracteres)
    if pd.notna(row.get('contract_object')):
        title = str(row['contract_object'])[:50].lower().strip()
        title = ''.join(e for e in title if e.isalnum() or e.isspace())
        key_parts.append(title)
    
    # Usar CPV
    if pd.notna(row.get('cpv_code')):
        key_parts.append(str(row['cpv_code']))
    
    # Usar preço (arredondado)
    if pd.notna(row.get('contract_price')):
        price = float(row['contract_price'])
        price_rounded = round(price, -3)  # Arredonda para milhares
        key_parts.append(str(price_rounded))
    
    # Usar autoridade
    if pd.notna(row.get('contracting_authority')):
        auth = str(row['contracting_authority'])[:30].lower().strip()
        auth = ''.join(e for e in auth if e.isalnum() or e.isspace())
        key_parts.append(auth)
    
    return "_".join(key_parts)

def _save_deduplication_report(df, duplicates):
    """Save deduplication report."""
    report = {
        "total_tenders_before": len(df),
        "duplicates_found": len(duplicates),
        "total_tenders_after": len(df) - len(duplicates),
        "duplicate_details": []
    }
    
    # Agrupar duplicados por chave
    grouped = duplicates.groupby('dedupe_key')
    
    for key, group in grouped:
        sources = group['source'].unique().tolist()
        report["duplicate_details"].append({
            "dedupe_key": key,
            "count": len(group),
            "sources": sources,
            "titles": group['contract_object'].head(2).tolist()
        })
    
    # Salvar relatório
    import json
    report_path = project_root / "data/silver/tenders/deduplication_report.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    
    print(f"Relatório salvo: {report_path}")

if __name__ == "__main__":
    deduplicate_tenders()