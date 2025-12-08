"""Template for creating new source parsers.

Copy this file and implement the parse functions for your data source.

Example sources:
- EU TED (JSON/XML from EU Tenders platform)
- VORTAL (HTML scraping or API)
- France Open Tender (CSV/JSON)
- Partner teams (Parquet files)
"""

from pathlib import Path
from typing import Optional

from src.models import (
    ContractType,
    Entity,
    ProcedureType,
    Tender,
    TenderSource,
)


def parse_YOUR_SOURCE(file_path: Path) -> list[Tender]:
    """Parse YOUR_SOURCE data into list of Tenders.

    Args:
        file_path: Path to data file (CSV/JSON/Parquet/etc)

    Returns:
        List of parsed Tender objects

    Example implementation:
        1. Read file (CSV, JSON, Parquet, etc)
        2. For each record:
           - Map fields to Tender model
           - Normalize values (dates, currencies, enums)
           - Handle missing/optional fields
        3. Return list of Tenders
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    tenders = []

    # TODO: Implement your parsing logic here
    # Example for JSON:
    # import json
    # with open(file_path) as f:
    #     data = json.load(f)
    #     for record in data['tenders']:
    #         tender = parse_record(record)
    #         tenders.append(tender)

    print(f"[YOUR_SOURCE Parser] Parsed {len(tenders)} tenders")
    return tenders


def parse_record(record: dict) -> Tender:
    """Parse a single record into Tender.

    Args:
        record: Raw data record from source

    Returns:
        Tender object

    Example mappings:
        Source field → Tender field
        'title' → contract_object
        'buyer_name' → contracting_authorities
        'value' → contract_price
        'published' → publication_date
    """
    # Map procedure type
    procedure_type = map_procedure_type(record.get('procedure_type')) # type: ignore

    # Build tender
    tender = Tender(
        source=TenderSource.YOUR_SOURCE,  # Add to TenderSource enum first! # type: ignore
        source_id=record['id'],
        contract_object=record['title'],
        procedure_type=procedure_type,
        contract_types=[ContractType.OTHER],  # Map appropriately
        cpv_codes=[],  # Parse if available
        contracting_authorities=[
            Entity(name=record.get('buyer_name'), nipc=None)  # type: ignore
        ] if record.get('buyer_name') else [],
        contractors=[],
        contract_price=None,  # Parse currency
        publication_date=None,  # Parse date format
        # ... map other fields
    )  # type: ignore

    return tender


def map_procedure_type(source_value: str) -> ProcedureType:
    """Map source-specific procedure type to ProcedureType enum.

    Args:
        source_value: Procedure type from source data

    Returns:
        Mapped ProcedureType

    Example mappings:
        English → Portuguese
        'Open procedure' → CONCURSO_PUBLICO
        'Restricted' → CONCURSO_LIMITADO_POR_PREVIO
        'Direct award' → AJUSTE_DIRETO_REGIME_GERAL
    """
    mapping = {
        # TODO: Add your mappings here
        # 'source_value': ProcedureType.ENUM_VALUE,
    }

    return mapping.get(source_value, ProcedureType.UNKNOWN)


# Add other helper functions as needed:
# - parse_currency() for different formats
# - parse_date() for different date formats
# - extract_entities() for different entity formats
