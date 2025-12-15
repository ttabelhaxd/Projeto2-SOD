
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

    # Try both 'DT' (new field) and 'deadline' (old field)
    # Note: DT can be a list in TED API
    deadline_value = notice.get('DT', notice.get('deadline', ''))
    if isinstance(deadline_value, list) and deadline_value:
        deadline_str = deadline_value[0]
    else:
        deadline_str = deadline_value
    deadline_date = parse_ted_date(deadline_str)

    # Extract CPV codes (try both 'classification-cpv' and 'CPV' fields)
    cpv_codes = []
    cpv_data = notice.get('classification-cpv', notice.get('CPV', []))

    if isinstance(cpv_data, list):
        for cpv_item in cpv_data:
            if isinstance(cpv_item, dict):
                cpv_code = cpv_item.get('code', '')
                cpv_desc = cpv_item.get('description', '')
            elif isinstance(cpv_item, str):
                # CPV code as string (format: "12345678-9")
                cpv_code = cpv_item
                cpv_desc = None
            else:
                continue

            if cpv_code:
                # Handle description - ensure it's string or None (not empty string)
                desc = None
                if cpv_desc and cpv_desc not in [None, '', 'None']:
                    desc = str(cpv_desc)[:200]

                cpv_codes.append(
                    CPVCode(
                        code=str(cpv_code),
                        description=desc,
                        cpv_type=CPVType.PRINCIPAL,
                    )
                )

    # Extract buyer/authority with country
    buyer_name = notice.get('buyer-name', '')
    buyer_country = notice.get('buyer-country', notice.get('CY', ''))  # Try both fields

    # Handle buyer_country if it's a list
    if isinstance(buyer_country, list) and buyer_country:
        buyer_country = buyer_country[0]

    authorities = []
    if buyer_name:
        # Handle buyer_name - can be string, dict, or list
        name_str = ''

        if isinstance(buyer_name, list):
            # If it's a list, take the first element
            name_str = buyer_name[0] if buyer_name else ''
            if isinstance(name_str, dict):
                # If first element is dict, extract name
                name_str = name_str.get('eng', name_str.get('en', ''))
                if not name_str and name_str:
                    name_str = list(name_str.values())[0] if name_str.values() else ''
        elif isinstance(buyer_name, dict):
            # Extract English name or first available
            # Note: values in TED API are lists, not strings!
            name_value = buyer_name.get('eng', buyer_name.get('en', ''))

            # Handle if value is a list (common in TED API)
            if isinstance(name_value, list) and name_value:
                name_str = name_value[0]
            elif name_value:
                name_str = name_value
            elif buyer_name:
                # Try first available language
                first_value = list(buyer_name.values())[0] if buyer_name.values() else ''
                if isinstance(first_value, list) and first_value:
                    name_str = first_value[0]
                else:
                    name_str = first_value
        else:
            name_str = str(buyer_name).strip()

        # Ensure name_str is a string
        if name_str and isinstance(name_str, str):
            authorities.append(Entity(
                name=str(name_str)[:200],
                country=str(buyer_country) if buyer_country else None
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
    """Parse TED date string (format: YYYY-MM-DD or YYYY-MM-DD+HH:MM with timezone)."""
    if not date_str:
        return None

    try:
        # TED dates can include timezone info like "2016-02-20+01:00"
        # Remove timezone part (everything after + or -)
        date_only = date_str.strip()

        # Split on timezone markers
        if '+' in date_only:
            date_only = date_only.split('+')[0]
        elif date_only.count('-') > 2:  # Has timezone with minus (e.g., -05:00)
            # Keep only first 3 parts (YYYY-MM-DD)
            parts = date_only.split('-')
            date_only = '-'.join(parts[:3])

        # Remove time part if present (T separator)
        if 'T' in date_only:
            date_only = date_only.split('T')[0]

        # Try standard ISO format first
        return datetime.strptime(date_only.strip(), "%Y-%m-%d").date()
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
