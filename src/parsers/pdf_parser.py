"""Parser for PDF tender documents (e.g., Contrato12048266.pdf).

Converts PDF tender documents to the unified Tender model.
"""

import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Dict, Any
import pdfplumber
import json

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


def parse_pdf(pdf_path: Path) -> Optional[Tender]:
    """Parse a single PDF file into a Tender.

    Args:
        pdf_path: Path to the PDF file

    Returns:
        Tender object if successful, None otherwise
    """
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    try:
        print(f"[PDF Parser] Processing {pdf_path.name}")
        
        # Extract text from PDF
        text = extract_text_from_pdf(pdf_path)
        
        if not text:
            print(f"[PDF Parser] No text extracted from {pdf_path.name}")
            return None
        
        # Parse the extracted text
        tender_data = parse_pdf_text(text, pdf_path.name)
        
        if tender_data:
            tender = build_tender_from_pdf_data(tender_data, pdf_path)
            return tender
        else:
            print(f"[PDF Parser] Could not parse data from {pdf_path.name}")
            return None

    except Exception as e:
        print(f"[PDF Parser] Error parsing {pdf_path}: {e}")
        import traceback
        traceback.print_exc()
        return None


def extract_text_from_pdf(pdf_path: Path) -> str:
    """Extract text from PDF using pdfplumber."""
    try:
        text = ""
        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages, start=1):
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
                
                # Try to extract tables as well
                tables = page.extract_tables()
                for table in tables:
                    if table:
                        for row in table:
                            if row:
                                row_text = " | ".join([str(cell) if cell else "" for cell in row])
                                text += row_text + "\n"
        
        return text.strip()
    
    except Exception as e:
        print(f"[PDF Parser] Error extracting text from PDF: {e}")
        return ""


def parse_pdf_text(text: str, filename: str) -> Dict[str, Any]:
    """Parse extracted PDF text to extract tender fields.
    
    Based on the example PDF structure:
    - First page has a table with key-value pairs
    - Second page has additional information
    
    Args:
        text: Extracted text from PDF
        filename: Original PDF filename
        
    Returns:
        Dictionary with extracted tender data
    """
    data = {
        "filename": filename,
        "source": "PDF",
        "is_pdf": True,
    }
    
    # Common patterns in Portuguese tender PDFs
    patterns = {
        "publication_date": r"(?:Data da publicação|Data de publicação)[:\s]*([\d\-\./]+)",
        "contract_date": r"(?:Data do contrato|Data de celebração)[:\s]*([\d\-\./]+)",
        "closing_date": r"(?:Data do fecho|Data de fecho)[:\s]*([\d\-\./]+)",
        "contract_object": r"(?:Objeto do contrato|Objeto)[:\s]*(.+)",
        "contract_types": r"(?:Tipos de contrato|Tipo de contrato)[:\s]*(.+)",
        "procedure_type": r"(?:Tipo de procedimento|Procedimento)[:\s]*(.+)",
        "contract_price": r"(?:Preço contratual|Valor)[:\s]*([\d\.,]+\s*€?)",
        "effective_total_price": r"(?:Preço total efetivo|Valor total)[:\s]*([\d\.,]+\s*€?)",
        "execution_deadline": r"(?:Prazo de execução|Prazo)[:\s]*([\d]+\s*(?:dias|meses|anos|dias úteis))",
        "execution_location": r"(?:Local de execução|Local)[:\s]*(.+)",
        "cpv_codes": r"(?:CPVs|CPV|Código CPV)[:\s]*([\d\-\.]+)",
        "legal_basis": r"(?:Fundamentação|Fundamento)[:\s]*(.+)",
        "regime": r"(?:Regime)[:\s]*(.+)",
        "termination_cause": r"(?:Causa da extinção do contrato|Causa de extinção)[:\s]*(.+)",
        "framework_agreement_id": r"(?:Nº do acordo quadro|Número do acordo quadro)[:\s]*(.+)",
        "framework_agreement_description": r"(?:Descrição do acordo quadro)[:\s]*(.+)",
    }
    
    # Extract using patterns
    for field, pattern in patterns.items():
        match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if match:
            value = match.group(1).strip()
            if value and value.lower() not in ["-", "não aplicável", "não aplicável.", ""]:
                data[field] = value
    
    # Special handling for entities (often in table format)
    # Look for "Entidades adjudicantes" and "Entidades adjudicatárias"
    entity_patterns = [
        (r"Entidades adjudicantes[:\s]*(.+?)(?=\n\s*\n|\n\s*[A-Z]|\Z)", "contracting_authorities"),
        (r"Entidades adjudicatárias[:\s]*(.+?)(?=\n\s*\n|\n\s*[A-Z]|\Z)", "contractors"),
        (r"Entidade[s]? adjudicante[s]?[:\s]*(.+?)(?=\n\s*\n|\n\s*[A-Z]|\Z)", "contracting_authorities"),
        (r"Entidade[s]? adjudicatária[s]?[:\s]*(.+?)(?=\n\s*\n|\n\s*[A-Z]|\Z)", "contractors"),
    ]
    
    for pattern, field in entity_patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            value = match.group(1).strip()
            if value and value.lower() not in ["-", "não aplicável", "não aplicável.", ""]:
                data[field] = value
    
    # Extract NIPC from entity strings (e.g., "Águas do Alto Minho, S. A. (515486159)")
    for field in ["contracting_authorities", "contractors"]:
        if field in data:
            # Try to extract NIPC from parentheses
            nipc_match = re.search(r'\((\d{9})\)', data[field])
            if nipc_match:
                data[f"{field}_nipc"] = nipc_match.group(1)
                # Remove NIPC from name
                data[field] = re.sub(r'\s*\(\d{9}\)', '', data[field]).strip()
    
    # If we couldn't extract CPV from pattern, look for CPV code anywhere in text
    if "cpv_codes" not in data:
        cpv_match = re.search(r'(\d{8}(?:-\d)?)', text)
        if cpv_match:
            data["cpv_codes"] = cpv_match.group(1)
    
    # Extract currency amount with more flexible pattern
    if "contract_price" not in data:
        # Look for amounts with € symbol
        price_matches = re.findall(r'([\d\.]+\s*,\s*\d+)\s*€', text)
        if price_matches:
            data["contract_price"] = price_matches[0] + " €"
    
    return data


def build_tender_from_pdf_data(data: Dict[str, Any], pdf_path: Path) -> Tender:
    """Build a Tender object from extracted PDF data."""
    
    # Parse dates
    publication_date = parse_pdf_date(data.get("publication_date"))
    contract_date = parse_pdf_date(data.get("contract_date"))
    closing_date = parse_pdf_date(data.get("closing_date"))
    
    # Parse prices (Portuguese format: "10.575,00 €")
    contract_price = parse_pdf_currency(data.get("contract_price"))
    effective_total_price = parse_pdf_currency(data.get("effective_total_price"))
    
    # Parse CPV codes
    cpv_codes = []
    cpv_str = data.get("cpv_codes")
    if cpv_str:
        # Clean CPV string
        cpv_clean = str(cpv_str).strip()
        if cpv_clean and cpv_clean.lower() not in ["-", "não aplicável"]:
            cpv_codes.append(
                CPVCode(
                    code=cpv_clean,
                    description=f"CPV {cpv_clean} - from PDF",
                    cpv_type=CPVType.PRINCIPAL,
                )
            )
    
    # Parse entities
    contracting_authorities = []
    contractors = []
    
    # Contracting authorities
    auth_str = data.get("contracting_authorities")
    if auth_str:
        auth_name = str(auth_str).strip()
        auth_nipc = data.get("contracting_authorities_nipc")
        if auth_name and auth_name.lower() not in ["-", "não aplicável"]:
            contracting_authorities.append(
                Entity(name=auth_name, nipc=auth_nipc, country="PT")
            )
    
    # Contractors
    contractor_str = data.get("contractors")
    if contractor_str:
        contractor_name = str(contractor_str).strip()
        contractor_nipc = data.get("contractors_nipc")
        if contractor_name and contractor_name.lower() not in ["-", "não aplicável"]:
            contractors.append(
                Entity(name=contractor_name, nipc=contractor_nipc, country="PT")
            )
    
    # Map procedure type
    procedure_type_str = data.get("procedure_type", "")
    procedure_type = map_pdf_procedure_type(procedure_type_str)
    
    # Map contract types
    contract_types = []
    contract_type_str = data.get("contract_types", "")
    if contract_type_str:
        # Try to map to known contract types
        contract_type_lower = contract_type_str.lower()
        if "aquisição de bens" in contract_type_lower or "bens móveis" in contract_type_lower:
            contract_types.append(ContractType.AQUISICAO_BENS_MOVEIS)
        elif "serviços" in contract_type_lower or "aquisição de serviços" in contract_type_lower:
            contract_types.append(ContractType.AQUISICAO_SERVICOS)
        elif "empreitada" in contract_type_lower or "obras públicas" in contract_type_lower:
            contract_types.append(ContractType.EMPREITADA_OBRAS_PUBLICAS)
        elif "locação" in contract_type_lower:
            contract_types.append(ContractType.LOCACAO_BENS_MOVEIS)
        else:
            contract_types.append(ContractType.OTHER)
    
    if not contract_types:
        contract_types = [ContractType.OTHER]
    
    # Map regime
    regime = None
    regime_str = data.get("regime", "")
    if regime_str:
        try:
            regime = Regime(regime_str)
        except ValueError:
            if "código dos contratos públicos" in regime_str.lower():
                regime = Regime.CCP
    
    # Determine contract state
    state = ContractState.PUBLICADO
    if closing_date and datetime.now().date() > closing_date:
        state = ContractState.CONCLUIDO
    
    # Extract execution location details
    execution_location = data.get("execution_location", "")
    execution_country = "PT"  # Default for Portuguese tenders
    execution_region = None
    execution_municipality = None
    
    if execution_location:
        # Try to extract region/municipality from location string
        location_parts = execution_location.split(",")
        if len(location_parts) >= 2:
            execution_country = location_parts[0].strip()
            execution_region = location_parts[1].strip() if len(location_parts) > 1 else None
            execution_municipality = location_parts[2].strip() if len(location_parts) > 2 else None
    
    # Build tender with extra metadata for PDF-specific data
    extra_metadata = {
        "pdf_filename": data.get("filename"),
        "extracted_text_length": len(str(data.get("extracted_text", ""))),
        "parsing_method": "pdfplumber",
    }
    
    tender = Tender(
        source=TenderSource.BASE,  # Assuming PDFs are from BASE.gov.pt
        source_id=f"PDF_{pdf_path.stem}",
        contract_object=data.get("contract_object", f"Contrato PDF {pdf_path.stem}"),
        procedure_type=procedure_type,
        contract_types=contract_types,
        cpv_codes=cpv_codes,
        contracting_authorities=contracting_authorities,
        contractors=contractors,
        contract_price=contract_price,
        effective_total_price=effective_total_price,
        currency="EUR",
        publication_date=publication_date,
        contract_date=contract_date,
        closing_date=closing_date,
        execution_deadline=data.get("execution_deadline"),
        execution_location=execution_location,
        execution_country=execution_country,
        execution_region=execution_region,
        execution_municipality=execution_municipality,
        state=state,
        termination_cause=data.get("termination_cause"),
        legal_basis=data.get("legal_basis"),
        regime=regime,
        framework_agreement_id=data.get("framework_agreement_id"),
        framework_agreement_description=data.get("framework_agreement_description"),
        source_url=None,  # PDFs are local files
        extracted_at=datetime.now(),
        extra_metadata=extra_metadata,
    )  # type: ignore
    
    return tender


def parse_pdf_date(date_str: Optional[str]) -> Optional[datetime.date]:
    """Parse date from PDF string (various Portuguese formats)."""
    if not date_str or date_str.strip() in ["", "-", "Não aplicável"]:
        return None
    
    date_str = date_str.strip()
    
    formats = [
        "%d-%m-%Y",  # 10-12-2025
        "%d/%m/%Y",  # 10/12/2025
        "%d.%m.%Y",  # 10.12.2025
        "%Y-%m-%d",  # 2025-12-10
        "%Y/%m/%d",  # 2025/12/10
    ]
    
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    
    return None


def parse_pdf_currency(currency_str: Optional[str]) -> Optional[Decimal]:
    """Parse Portuguese currency format from PDF.
    
    Examples: "10.575,00 €" -> Decimal("10575.00")
    """
    if not currency_str or currency_str.strip() in ["", "-", "Não aplicável"]:
        return None
    
    try:
        # Remove currency symbol and spaces
        cleaned = currency_str.replace("€", "").replace(" ", "").strip()
        
        # Handle Portuguese format: 10.575,00 -> 10575.00
        if "," in cleaned and "." in cleaned:
            # Has both thousands separator and decimal: 10.575,00
            cleaned = cleaned.replace(".", "").replace(",", ".")
        elif "," in cleaned:
            # Only comma as decimal separator: 10575,00
            cleaned = cleaned.replace(",", ".")
        
        return Decimal(cleaned)
    except Exception as e:
        print(f"[PDF Parser] Error parsing currency '{currency_str}': {e}")
        return None


def map_pdf_procedure_type(source_value: str) -> ProcedureType:
    """Map procedure type string from PDF to ProcedureType enum."""
    if not source_value:
        return ProcedureType.UNKNOWN
    
    source_lower = source_value.lower().strip()
    
    # Portuguese mappings
    if "ajuste direto" in source_lower:
        if "simplificado" in source_lower:
            return ProcedureType.AJUSTE_DIRETO_SIMPLIFICADO
        elif "com publicação" in source_lower:
            return ProcedureType.AJUSTE_DIRETO_COM_PUBLICACAO
        else:
            return ProcedureType.AJUSTE_DIRETO_REGIME_GERAL
    elif "concurso público" in source_lower:
        return ProcedureType.CONCURSO_PUBLICO
    elif "concurso limitado" in source_lower:
        return ProcedureType.CONCURSO_LIMITADO_POR_PREVIO
    elif "consulta prévia" in source_lower:
        if "simplificada" in source_lower:
            return ProcedureType.CONSULTA_PREVIA_SIMPLIFICADA
        else:
            return ProcedureType.CONSULTA_PREVIA
    elif "acordo quadro" in source_lower or "acordo-quadro" in source_lower:
        return ProcedureType.ACORDO_QUADRO
    elif "diálogo concorrencial" in source_lower:
        return ProcedureType.DIALOGO_CONCORRENCIAL
    elif "negociação" in source_lower:
        return ProcedureType.PROCEDIMENTO_NEGOCIACAO
    elif "parceria" in source_lower and "inovação" in source_lower:
        return ProcedureType.PARCERIA_INOVACAO
    
    return ProcedureType.UNKNOWN


def parse_all_pdf_files(directory: Path) -> List[Tender]:
    """Parse all PDF files in a directory."""
    if not directory.exists():
        raise FileNotFoundError(f"Directory not found: {directory}")
    
    all_tenders = []
    
    # Find all PDF files
    pdf_files = list(directory.rglob("*.pdf"))
    pdf_files.sort()
    
    print(f"[PDF Parser] Found {len(pdf_files)} PDF files in {directory}")
    
    for pdf_file in pdf_files:
        try:
            tender = parse_pdf(pdf_file)
            if tender:
                all_tenders.append(tender)
                print(f"  ✓ {pdf_file.name}: parsed successfully")
            else:
                print(f"  ✗ {pdf_file.name}: could not parse")
        except Exception as e:
            print(f"  ✗ {pdf_file.name}: error - {e}")
    
    print(f"[PDF Parser] Total: {len(all_tenders)} tenders from {len(pdf_files)} PDF files")
    
    return all_tenders