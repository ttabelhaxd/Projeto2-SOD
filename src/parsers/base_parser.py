"""Parser for BASE.gov.pt (Portuguese procurement platform)."""

import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Optional

from src.models import (
    CPVCode,
    ContractState,
    ContractType,
    CPVType,
    Entity,
    ProcedureType,
    Regime,
    Tender,
    TenderSource,
)


def parse_currency_value(value_str: str) -> Optional[Decimal]:
    """Parse Portuguese currency format to Decimal.

    Examples: '10.684,71 €' -> Decimal('10684.71')
    """
    if not value_str or value_str.strip() == "":
        return None
    try:
        cleaned = value_str.replace("€", "").replace(" ", "").strip()
        cleaned = cleaned.replace(".", "").replace(",", ".")
        return Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return None


def parse_date(date_str: str) -> Optional[datetime.date]:  # type: ignore
    """Parse DD-MM-YYYY format to date."""
    if not date_str or date_str.strip() == "":
        return None
    try:
        return datetime.strptime(date_str.strip(), "%d-%m-%Y").date()
    except ValueError:
        return None


def extract_nipc(entity_str: str) -> Optional[str]:
    """Extract NIPC (9-digit tax ID) from 'Entity Name (123456789)' format."""
    if not entity_str or "(" not in entity_str:
        return None
    try:
        start = entity_str.rfind("(")
        end = entity_str.rfind(")")
        if start != -1 and end != -1:
            nipc = entity_str[start + 1 : end].strip()
            if nipc.isdigit() and len(nipc) == 9:
                return nipc
    except Exception:
        pass
    return None


def extract_entity_name(entity_str: str) -> str:
    """Extract entity name without NIPC."""
    if not entity_str:
        return ""
    if "(" in entity_str:
        return entity_str[: entity_str.rfind("(")].strip()
    return entity_str.strip()


def parse_entities(entities_str: str) -> list[Entity]:
    """Parse semicolon-separated entities."""
    if not entities_str or entities_str.strip() == "" or entities_str.strip().lower() == "false":
        return []

    entities = []
    for entity_str in entities_str.split(";"):
        entity_str = entity_str.strip()
        if not entity_str or entity_str.lower() == "false":
            continue

        name = extract_entity_name(entity_str)
        nipc = extract_nipc(entity_str)

        if name and name.lower() != "false":
            entities.append(Entity(name=name, nipc=nipc))  # type: ignore

    return entities


def parse_contract_types(types_str: str) -> list[ContractType]:
    """Parse semicolon-separated contract types."""
    if not types_str or types_str.strip() == "":
        return []

    types = []
    for type_str in types_str.split(";"):
        type_str = type_str.strip()
        if not type_str:
            continue
        try:
            types.append(ContractType(type_str))
        except ValueError:
            types.append(ContractType.OTHER)
    return types


def parse_csv_row(row: dict) -> Tender:
    """Parse a BASE.gov.pt CSV row into Tender model.

    Args:
        row: Dict from csv.DictReader

    Returns:
        Tender object with all BASE.gov.pt fields mapped
    """
    # Handle BOM in field names
    contract_object_key = next(
        (k for k in row.keys() if "Objeto do Contrato" in k), "Objeto do Contrato"
    )

    # Parse CPV
    cpv_codes = []
    cpv_code = row.get("CPV", "").strip()
    if cpv_code:
        cpv_codes.append(
            CPVCode(
                code=cpv_code,
                description=row.get("CPV Designação", "").strip(),
                cpv_type=CPVType(row.get("CPV Tipo", "Principal").strip())
                if row.get("CPV Tipo")
                else CPVType.PRINCIPAL,
                value=parse_currency_value(row.get("CPV Valor", "")),
            )
        )

    # Parse procedure type
    procedure_str = row.get("Tipo de Procedimento", "").strip()
    try:
        procedure_type = ProcedureType(procedure_str)
    except ValueError:
        procedure_type = ProcedureType.UNKNOWN

    # Parse state
    state_str = row.get("Estado", "").strip()
    if not state_str:
        state_str = "Não aplicável"
    try:
        state = ContractState(state_str)
    except ValueError:
        state = ContractState.NAO_APLICAVEL

    # Parse regime
    regime_str = row.get("Regime", "").strip()
    try:
        regime = Regime(regime_str) if regime_str else None
    except ValueError:
        regime = Regime.UNKNOWN

    # Parse booleans
    centralized = row.get("Procedimento Centralizado", "false").lower() == "true"
    eu_framework = (
        row.get(
            "Aquisição ao Abrigo de Acordo Quadro de outro Estado-membro da UE", "false"
        ).lower()
        == "true"
    )

    # Create tender
    tender = Tender(
        source=TenderSource.BASE,
        source_id=row.get(contract_object_key, "")[:100],
        contract_object=row.get(contract_object_key, "").strip(),
        procedure_type=procedure_type,
        contract_types=parse_contract_types(row.get("Tipo(s) de Contrato", "")),
        cpv_codes=cpv_codes,
        contracting_authorities=parse_entities(row.get("Entidade(s) Adjudicante(s)", "")),
        contractors=parse_entities(row.get("Entidade(s) Adjudicatária(s)", "")),
        supplier_list=parse_entities(row.get("Lista de Fornecedores (cocontratantes)", "")),
        contract_price=parse_currency_value(row.get("Preço Contratual", "")),
        effective_total_price=parse_currency_value(row.get("Preço Total Efetivo", "")),
        publication_date=parse_date(row.get("Data de Publicação", "")),
        contract_date=parse_date(row.get("Data de Celebração do Contrato", "")),
        closing_date=parse_date(row.get("Data de Fecho do Contrato", "")),
        execution_deadline=row.get("Prazo de Execução", "").strip() or None,
        execution_location=row.get("Local de Execução", "").strip() or None,
        state=state,
        termination_cause=row.get("Causa de Extinção do Contrato", "").strip() or None,
        legal_basis=row.get("Fundamentação", "").strip() or None,
        regime=regime,
        ccp_compliant=row.get("CCP", "false").lower() == "true",
        framework_agreement_id=(
            None
            if row.get("N.º registo do Acordo Quadro", "").strip().lower()
            in ("", "não aplicável.", "não aplicável")
            else row.get("N.º registo do Acordo Quadro", "").strip()
        ),
        framework_agreement_description=(
            None
            if row.get("Descrição do Acordo Quadro", "").strip().lower()
            in ("", "não aplicável.", "não aplicável")
            else row.get("Descrição do Acordo Quadro", "").strip()
        ),
        acquisition_under_eu_framework=eu_framework,
        centralized_procedure=centralized,
        procurement_documents_url=row.get("Ligação para Peças do Procedimento", "").strip()
        or None,
    )  # type: ignore

    return tender


def parse_base_csv(csv_path: Path) -> list[Tender]:
    """Parse BASE.gov.pt CSV file into list of Tenders.

    Args:
        csv_path: Path to BASE.gov.pt CSV file

    Returns:
        List of parsed Tender objects

    Raises:
        FileNotFoundError: If CSV file doesn't exist
    """
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    tenders = []
    errors = []

    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter=";")

        for i, row in enumerate(reader, start=1):
            try:
                tender = parse_csv_row(row)
                tenders.append(tender)
            except Exception as e:
                errors.append((i, str(e)))
                print(f"[BASE Parser] Error parsing row {i}: {e}")

    if errors:
        print(f"[BASE Parser] Parsed {len(tenders)} tenders with {len(errors)} errors")
    else:
        print(f"[BASE Parser] Successfully parsed {len(tenders)} tenders")

    return tenders
