
"""Parser for EU TED (Tenders Electronic Daily) API data.

Converts TED JSON responses to the unified Tender model.

API Documentation: https://api.ted.europa.eu/swagger
"""

import json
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


def parse_ted_json(json_path: Path) -> List[Tender]:
    """Parse TED API JSON file into list of Tenders.

    Args:
        json_path: Path to TED JSON response file

    Returns:
        List of parsed Tender objects

    Raises:
        FileNotFoundError: If JSON file doesn't exist
    """
    if not json_path.exists():
        raise FileNotFoundError(f"TED JSON file not found: {json_path}")

    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # TED API response structure
    notices = data.get('notices', [])
    
    tenders = []
    errors = []
    
    print(f"[TED Parser] Processing {len(notices)} notices from {json_path.name}")
    
    for i, notice in enumerate(notices, start=1):
        try:
            tender = parse_ted_notice(notice)
            if tender:
                tenders.append(tender)
        except Exception as e:
            errors.append((i, str(e)))
            print(f"[TED Parser] Error parsing notice {i}: {e}")
    
    if errors:
        print(f"[TED Parser] Parsed {len(tenders)} tenders with {len(errors)} errors")
    else:
        print(f"[TED Parser] Successfully parsed {len(tenders)} tenders")
    
    return tenders


def parse_ted_notice(notice: Dict) -> Optional[Tender]:
    """Parse a single TED notice into Tender model.
    
    TED API fields reference:
    - ND: Notice number
    - notice-title: Multilingual title {lang: text}
    - PD: Publication date
    - buyer-name: Buying authority name
    - contract-url: Link to full notice
    - CPV: List of CPV codes (can be list of strings or dicts)
    - country: Country code
    - deadline: Submission deadline
    
    Args:
        notice: Raw notice dict from TED API
        
    Returns:
        Tender object or None if invalid
    """
    # Extract basic fields
    notice_id = notice.get('ND', '')
    if not notice_id:
        return None
    
    # Get title in English or first available language
    title_data = notice.get('notice-title', {})
    if isinstance(title_data, dict):
        title = title_data.get('eng', '')
        if not title and title_data:
            # Get first available language
            title = list(title_data.values())[0]
    else:
        title = str(title_data)
    
    if not title:
        title = f"TED Notice {notice_id}"
    
    # Parse dates
    pub_date_str = notice.get('PD', '')
    pub_date = parse_ted_date(pub_date_str)
    
    deadline_str = notice.get('deadline', '')
    deadline_date = parse_ted_date(deadline_str)
    
    # Extract CPV codes
    cpv_codes = []
    cpv_data = notice.get('CPV', [])
    if isinstance(cpv_data, list):
        for cpv_item in cpv_data:
            if isinstance(cpv_item, dict):
                cpv_code = cpv_item.get('code', '')
                cpv_desc = cpv_item.get('description', '')
            elif isinstance(cpv_item, str):
                cpv_code = cpv_item
                cpv_desc = f"CPV {cpv_item}"
            else:
                continue
                
            if cpv_code:
                cpv_codes.append(
                    CPVCode(
                        code=str(cpv_code),
                        description=str(cpv_desc)[:200],
                        cpv_type=CPVType.PRINCIPAL,
                    )
                )
    
    # Extract buyer/authority
    buyer_name = notice.get('buyer-name', '')
    authorities = []
    if buyer_name:
        authorities.append(Entity(
            name=str(buyer_name)[:200], 
            country=notice.get('country', '')
        ))
    
    # Determine procedure type (default to open procedure for TED)
    procedure_type = ProcedureType.CONCURSO_PUBLICO
    
    # Determine contract type based on CPV codes or title
    contract_types = [ContractType.AQUISICAO_SERVICOS]  # Default
    
    # Check if title suggests specific contract types
    title_lower = title.lower()
    if any(word in title_lower for word in ['construction', 'obra', 'construção', 'building']):
        contract_types = [ContractType.EMPREITADA_OBRAS_PUBLICAS]
    elif any(word in title_lower for word in ['equipment', 'equipamento', 'material', 'goods', 'bens']):
        contract_types = [ContractType.AQUISICAO_BENS_MOVEIS]
    
    # Determine contract state
    state = ContractState.PUBLICADO
    if deadline_date and datetime.now().date() > deadline_date:
        state = ContractState.CONCLUIDO
    
    # Build tender
    tender = Tender(
        source=TenderSource.EU_TED,
        source_id=f"TED_{notice_id}",
        contract_object=title[:500],
        procedure_type=procedure_type,
        contract_types=contract_types,
        cpv_codes=cpv_codes,
        contracting_authorities=authorities,
        contractors=[],  # TED doesn't provide winning bidders in search results
        currency='EUR',  # TED uses EUR
        publication_date=pub_date,
        closing_date=deadline_date,
        execution_country=notice.get('country', ''),
        state=state,
        source_url=notice.get('contract-url', ''),
        extracted_at=datetime.now(),
        acquisition_under_eu_framework=True,  # TED is EU-wide
    )  # type: ignore
    
    return tender


def parse_ted_date(date_str: str) -> Optional[datetime.date]:
    """Parse TED date string (format: YYYY-MM-DD)."""
    if not date_str:
        return None
    
    try:
        # TED dates are typically YYYY-MM-DD
        return datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except ValueError:
        try:
            # Try other common formats
            for fmt in ["%Y%m%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"]:
                try:
                    return datetime.strptime(date_str.strip(), fmt).date()
                except ValueError:
                    continue
        except:
            pass
    
    return None


def parse_ted_bulk_files(directory: Path) -> List[Tender]:
    """Parse multiple TED JSON files from a directory."""
    if not directory.exists():
        raise FileNotFoundError(f"Directory not found: {directory}")
    
    all_tenders = []
    
    # Find all TED JSON files
    json_files = list(directory.rglob("*.json"))
    json_files.sort()  # Process in chronological order
    
    print(f"[TED Parser] Found {len(json_files)} TED JSON files")
    
    for json_file in json_files:
        try:
            # Skip empty or small files
            if json_file.stat().st_size < 100:
                continue
                
            tenders = parse_ted_json(json_file)
            all_tenders.extend(tenders)
            print(f"  ✓ {json_file.name}: {len(tenders)} tenders")
        except Exception as e:
            print(f"  ✗ {json_file.name}: Error - {e}")
    
    print(f"[TED Parser] Total: {len(all_tenders)} tenders from {len(json_files)} files")
    
    return all_tenders
