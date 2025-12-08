"""Parser for partner data in Parquet format.

Converts partner Parquet files to the unified Tender model.
"""

import pandas as pd
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import List, Dict, Optional

from src.models import (
    CPVCode,
    ContractState,
    ContractType,
    CPVType,
    Entity,
    ProcedureType,
    Tender,
    TenderSource,
)


def parse_partner_parquet(parquet_path: Path) -> List[Tender]:
    """Parse partner Parquet file into list of Tenders.

    Args:
        parquet_path: Path to partner Parquet file

    Returns:
        List of parsed Tender objects

    Raises:
        FileNotFoundError: If Parquet file doesn't exist
    """
    if not parquet_path.exists():
        raise FileNotFoundError(f"Partner Parquet file not found: {parquet_path}")

    try:
        df = pd.read_parquet(parquet_path)
        print(f"[Partner Parser] Loaded {len(df)} rows from {parquet_path.name}")
    except Exception as e:
        print(f"[Partner Parser] Error reading Parquet: {e}")
        return []

    tenders = []
    errors = []

    for i, row in df.iterrows():
        try:
            tender = parse_partner_row(row)
            if tender:
                tenders.append(tender)
        except Exception as e:
            errors.append((i, str(e)))
            print(f"[Partner Parser] Error parsing row {i}: {e}")

    if errors:
        print(f"[Partner Parser] Parsed {len(tenders)} tenders with {len(errors)} errors")
    else:
        print(f"[Partner Parser] Successfully parsed {len(tenders)} tenders")

    return tenders


def parse_partner_row(row: pd.Series) -> Optional[Tender]:
    """Parse a single partner row into Tender model.
    
    Expected columns (partner schema):
    - tender_id: Unique identifier (required)
    - title: Tender title/description (required)
    - buyer: Contracting authority name (required)
    - publication_date: Date published (required)
    - deadline: Submission deadline (required)
    - cpv_code: CPV code (required)
    - estimated_value: Estimated value in EUR (required)
    - source: Data source name (required)
    - location: Geographic location (optional)
    - tender_type: Type of procurement (optional)
    - contact_email: Contact information (optional)
    - documents_url: Link to documents (optional)
    - description: Detailed description (optional)
    
    Args:
        row: Pandas Series representing a tender
        
    Returns:
        Tender object or None if invalid
    """
    # Required fields validation
    tender_id = row.get('tender_id', '')
    title = row.get('title', '')
    buyer = row.get('buyer', '')
    
    if not all([tender_id, title, buyer]):
        print(f"[Partner Parser] Missing required fields in row")
        return None
    
    # Parse dates
    pub_date = parse_partner_date(row.get('publication_date'))
    deadline_date = parse_partner_date(row.get('deadline'))
    
    # Parse CPV code
    cpv_codes = []
    cpv_code = str(row.get('cpv_code', '')).strip()
    if cpv_code:
        cpv_codes.append(
            CPVCode(
                code=cpv_code,
                description=f"CPV {cpv_code} - Partner data",
                cpv_type=CPVType.PRINCIPAL,
            )
        )
    
    # Parse value
    contract_price = None
    value = row.get('estimated_value')
    if pd.notna(value):
        try:
            contract_price = Decimal(str(value))
        except:
            contract_price = None
    
    # Determine procedure type
    tender_type = str(row.get('tender_type', '')).strip().upper()
    procedure_type = map_partner_procedure_type(tender_type)
    
    # Determine contract type based on CPV code or description
    contract_types = [ContractType.AQUISICAO_SERVICOS]  # Default
    
    if cpv_code:
        cpv_prefix = cpv_code[:2] if len(cpv_code) >= 2 else ''
        if cpv_prefix in ['33', '34', '38']:  # Medical/chemical/laboratory
            contract_types = [ContractType.AQUISICAO_BENS_MOVEIS]
        elif cpv_prefix in ['45']:  # Construction
            contract_types = [ContractType.EMPREITADA_OBRAS_PUBLICAS]
    
    # Determine contract state
    state = ContractState.PUBLICADO
    if deadline_date and datetime.now().date() > deadline_date:
        state = ContractState.CONCLUIDO
    
    # Extract location
    location = row.get('location', '')
    if pd.isna(location):
        location = ''
    
    # Determine source name
    source_name = str(row.get('source', '')).strip()
    if not source_name:
        source_name = "Partner Team"
    
    # Build tender (extra_metadata will use default empty dict)
    tender = Tender(
        source=TenderSource.PARTNER_TEAM,
        source_id=f"PARTNER_{tender_id}",
        contract_object=title,
        procedure_type=procedure_type,
        contract_types=contract_types,
        cpv_codes=cpv_codes,
        contracting_authorities=[Entity(name=buyer)],
        contractors=[],  # Partner data typically doesn't have winning bidders
        contract_price=contract_price,
        publication_date=pub_date,
        closing_date=deadline_date,
        execution_location=location,
        state=state,
        source_url=row.get('documents_url', '') if 'documents_url' in row else None,
        extracted_at=datetime.now(),
    )  # type: ignore
    
    return tender


def parse_partner_date(date_value) -> Optional[datetime.date]:
    """Parse date from various formats in partner data."""
    if pd.isna(date_value):
        return None
    
    try:
        # Try pandas datetime
        if isinstance(date_value, pd.Timestamp):
            return date_value.date()
        
        # Try string formats
        date_str = str(date_value).strip()
        
        # Common date formats
        formats = [
            "%Y-%m-%d",  # ISO
            "%d/%m/%Y",  # European
            "%d-%m-%Y",  # European with dashes
            "%Y/%m/%d",  # Alternative ISO
            "%d.%m.%Y",  # European with dots
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt).date()
            except ValueError:
                continue
        
        # Try to parse from mixed formats
        if len(date_str) == 8 and date_str.isdigit():  # YYYYMMDD
            return datetime.strptime(date_str, "%Y%m%d").date()
        
    except Exception:
        pass
    
    return None


def map_partner_procedure_type(partner_type: str) -> ProcedureType:
    """Map partner tender type to ProcedureType enum."""
    mapping = {
        # Partner types to BASE types
        'OPEN': ProcedureType.CONCURSO_PUBLICO,
        'OPEN_PROCEDURE': ProcedureType.CONCURSO_PUBLICO,
        'OPEN_COMPETITION': ProcedureType.CONCURSO_PUBLICO,
        'PUBLIC': ProcedureType.CONCURSO_PUBLICO,
        
        'RESTRICTED': ProcedureType.CONCURSO_LIMITADO_POR_PREVIO,
        'RESTRICTED_PROCEDURE': ProcedureType.CONCURSO_LIMITADO_POR_PREVIO,
        
        'DIRECT': ProcedureType.AJUSTE_DIRETO_REGIME_GERAL,
        'DIRECT_AWARD': ProcedureType.AJUSTE_DIRETO_REGIME_GERAL,
        'DIRECT_PROCUREMENT': ProcedureType.AJUSTE_DIRETO_REGIME_GERAL,
        
        'NEGOTIATED': ProcedureType.PROCEDIMENTO_NEGOCIACAO,
        'NEGOTIATED_PROCEDURE': ProcedureType.PROCEDIMENTO_NEGOCIACAO,
        
        'FRAMEWORK': ProcedureType.ACORDO_QUADRO,
        'FRAMEWORK_AGREEMENT': ProcedureType.ACORDO_QUADRO,
        
        'COMPETITIVE_DIALOGUE': ProcedureType.DIALOGO_CONCORRENCIAL,
        
        'INNOVATION': ProcedureType.PARCERIA_INOVACAO,
        'INNOVATION_PARTNERSHIP': ProcedureType.PARCERIA_INOVACAO,
        
        'CONSULTATION': ProcedureType.CONSULTA_PREVIA,
        'PRIOR_INFORMATION': ProcedureType.CONSULTA_PREVIA,
    }
    
    # Case-insensitive matching
    partner_type_upper = partner_type.upper()
    
    for key, value in mapping.items():
        if key in partner_type_upper:
            return value
    
    # Check for partial matches
    if any(word in partner_type_upper for word in ['OPEN', 'PUBLIC']):
        return ProcedureType.CONCURSO_PUBLICO
    elif any(word in partner_type_upper for word in ['RESTRICTED', 'LIMITED']):
        return ProcedureType.CONCURSO_LIMITADO_POR_PREVIO
    elif any(word in partner_type_upper for word in ['DIRECT', 'AWARD']):
        return ProcedureType.AJUSTE_DIRETO_REGIME_GERAL
    elif any(word in partner_type_upper for word in ['FRAMEWORK', 'AGREEMENT']):
        return ProcedureType.ACORDO_QUADRO
    elif any(word in partner_type_upper for word in ['NEGOTIATED', 'NEGOTIATION']):
        return ProcedureType.PROCEDIMENTO_NEGOCIACAO
    
    return ProcedureType.UNKNOWN


def parse_all_partner_files(directory: Path) -> List[Tender]:
    """Parse all partner Parquet files in a directory."""
    if not directory.exists():
        raise FileNotFoundError(f"Directory not found: {directory}")
    
    all_tenders = []
    
    # Find all Parquet files
    parquet_files = list(directory.rglob("*.parquet"))
    parquet_files.sort()  # Process in alphabetical order
    
    print(f"[Partner Parser] Found {len(parquet_files)} Parquet files")
    
    for parquet_file in parquet_files:
        try:
            # Skip example files
            if 'example' in parquet_file.name.lower():
                print(f"  ⏭️  Skipping example file: {parquet_file.name}")
                continue
                
            tenders = parse_partner_parquet(parquet_file)
            all_tenders.extend(tenders)
            print(f"  ✓ {parquet_file.name}: {len(tenders)} tenders")
        except Exception as e:
            print(f"  ✗ {parquet_file.name}: Error - {e}")
    
    # Deduplicate by source_id
    unique_tenders = {}
    for tender in all_tenders:
        if tender.source_id not in unique_tenders:
            unique_tenders[tender.source_id] = tender
    
    deduplicated = list(unique_tenders.values())
    
    print(f"[Partner Parser] Total: {len(deduplicated)} unique tenders from {len(parquet_files)} files")
    
    return deduplicated