"""Core tender data model for the E-Procurement pipeline.

This module defines the Tender schema that unifies data from multiple sources
(BASE.gov.pt, VORTAL, EU TED, etc.) following the Medallion architecture.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, field_validator, ConfigDict

from .enums import (
    ProcedureType,
    ContractType,
    ContractState,
    CPVType,
    Regime,
    TenderSource,
)


class Entity(BaseModel):
    """Represents a contracting authority or supplier entity."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., description="Entity name")
    nipc: Optional[str] = Field(None, description="Portuguese tax ID (NIPC)")
    country: Optional[str] = Field(None, description="Country code (ISO 3166-1 alpha-2)")

    @field_validator("nipc")
    @classmethod
    def validate_nipc(cls, v: Optional[str]) -> Optional[str]:
        """Validate NIPC format (9 digits)."""
        if v is None:
            return v
        # Remove non-digit characters
        cleaned = "".join(c for c in v if c.isdigit())
        if len(cleaned) != 9:
            return None  # Invalid NIPC, return None instead of raising
        return cleaned


class CPVCode(BaseModel):
    """Common Procurement Vocabulary classification."""

    model_config = ConfigDict(str_strip_whitespace=True)

    code: str = Field(..., description="CPV code (e.g., 31523000-8)")
    description: str = Field(..., description="CPV designation")
    cpv_type: CPVType = Field(default=CPVType.PRINCIPAL, description="Principal or complementary")
    value: Optional[Decimal] = Field(None, description="Value associated with this CPV", ge=0)

    @field_validator("code")
    @classmethod
    def validate_cpv_code(cls, v: str) -> str:
        """Validate CPV code format (8 digits + optional -N)."""
        # Basic validation - CPV codes are typically 8 digits with optional -N suffix
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("CPV code cannot be empty")
        return cleaned


class Tender(BaseModel):
    """Unified tender data model across all sources.

    This model represents a public procurement tender in the Silver layer,
    after cleaning and validation from Bronze layer raw data.

    The schema is designed to accommodate data from multiple sources while
    maintaining a consistent structure for downstream analytics (Gold layer).
    """

    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        use_enum_values=False,  # Keep enum objects for type safety
    )

    # ========================================================================
    # Core Identification
    # ========================================================================
    source: TenderSource = Field(..., description="Data source platform")
    source_id: str = Field(..., description="Unique ID in source platform")

    # ========================================================================
    # Contract Object & Classification
    # ========================================================================
    contract_object: str = Field(..., description="Objeto do Contrato - main description")
    procedure_type: ProcedureType = Field(..., description="Tipo de Procedimento")
    contract_types: list[ContractType] = Field(
        default_factory=list, description="Tipo(s) de Contrato - can be multiple"
    )

    cpv_codes: list[CPVCode] = Field(
        default_factory=list, description="CPV classifications with values"
    )

    # ========================================================================
    # Entities (Contracting Authorities & Suppliers)
    # ========================================================================
    contracting_authorities: list[Entity] = Field(
        default_factory=list, description="Entidade(s) Adjudicante(s)"
    )
    contractors: list[Entity] = Field(
        default_factory=list, description="Entidade(s) Adjudicatária(s) / awarded suppliers"
    )
    supplier_list: Optional[list[Entity]] = Field(
        None, description="Lista de Fornecedores (cocontratantes) - framework agreements"
    )

    # ========================================================================
    # Financial Information
    # ========================================================================
    contract_price: Optional[Decimal] = Field(
        None, description="Preço Contratual - initial contract value", ge=0
    )
    effective_total_price: Optional[Decimal] = Field(
        None, description="Preço Total Efetivo - actual paid amount", ge=0
    )
    currency: str = Field(default="EUR", description="Currency code (ISO 4217)")

    # ========================================================================
    # Timeline & Execution
    # ========================================================================
    publication_date: Optional[date] = Field(None, description="Data de Publicação")
    contract_date: Optional[date] = Field(None, description="Data de Celebração do Contrato")
    closing_date: Optional[date] = Field(None, description="Data de Fecho do Contrato")
    execution_deadline: Optional[str] = Field(
        None, description="Prazo de Execução (e.g., '30 dias', '6 meses')"
    )
    execution_deadline_days: Optional[int] = Field(
        None, description="Execution deadline normalized to days", ge=0
    )

    # ========================================================================
    # Location & Geographic Scope
    # ========================================================================
    execution_location: Optional[str] = Field(
        None, description="Local de Execução (free text, e.g., 'Portugal, Aveiro, Espinho')"
    )
    execution_country: Optional[str] = Field(
        None, description="Extracted country code (ISO 3166-1 alpha-2)"
    )
    execution_region: Optional[str] = Field(None, description="Extracted region/district")
    execution_municipality: Optional[str] = Field(None, description="Extracted municipality")

    # ========================================================================
    # Contract State & Lifecycle
    # ========================================================================
    state: ContractState = Field(default=ContractState.PUBLICADO, description="Estado")
    termination_cause: Optional[str] = Field(
        None, description="Causa de Extinção do Contrato"
    )
    deadline_change_reasons: Optional[list[str]] = Field(
        None, description="Causas das Alterações ao Prazo"
    )
    price_change_reasons: Optional[list[str]] = Field(
        None, description="Causas das Alterações ao Preço"
    )

    # ========================================================================
    # Legal & Regulatory
    # ========================================================================
    legal_basis: Optional[str] = Field(
        None, description="Fundamentação - legal justification (e.g., Artigo 20.º)"
    )
    regime: Optional[Regime] = Field(None, description="Legal regime (CCP, etc.)")
    material_criteria: Optional[bool] = Field(
        None, description="Critérios Materiais - whether material criteria apply"
    )
    ccp_compliant: Optional[bool] = Field(
        None, description="CCP - compliance with Código dos Contratos Públicos"
    )

    # ========================================================================
    # Framework Agreements & Special Procedures
    # ========================================================================
    framework_agreement_id: Optional[str] = Field(
        None, description="N.º registo do Acordo Quadro"
    )
    framework_agreement_description: Optional[str] = Field(
        None, description="Descrição do Acordo Quadro"
    )
    acquisition_under_eu_framework: bool = Field(
        default=False,
        description="Aquisição ao Abrigo de Acordo Quadro de outro Estado-membro da UE",
    )
    centralized_procedure: bool = Field(
        default=False, description="Procedimento Centralizado"
    )
    special_measures: Optional[bool] = Field(None, description="Medidas especiais")

    # ========================================================================
    # Documents & External References
    # ========================================================================
    procurement_documents_url: Optional[str] = Field(
        None, description="Ligação para Peças do Procedimento"
    )
    source_url: Optional[str] = Field(None, description="Original tender URL at source")

    # ========================================================================
    # Metadata & Processing
    # ========================================================================
    extracted_at: datetime = Field(
        default_factory=datetime.utcnow, description="When data was extracted from source"
    )

    @field_validator("execution_deadline")
    @classmethod
    def parse_execution_deadline(cls, v: Optional[str]) -> Optional[str]:
        """Keep original execution deadline format."""
        if v is None:
            return v
        return v.strip() if v.strip() else None

    @field_validator("contract_price", "effective_total_price")
    @classmethod
    def validate_prices(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        """Ensure prices are non-negative."""
        if v is not None and v < 0:
            return None  # Invalid negative price
        return v

    def to_dict(self) -> dict:
        """Convert tender to dictionary with enum values as strings."""
        return self.model_dump(mode="json", exclude_none=True)

    def to_parquet_dict(self) -> dict:
        """Convert to dictionary optimized for Parquet storage.

        Converts enums to strings and handles nested structures.
        """
        data = self.model_dump(mode="json", exclude_none=True)

        # Flatten CPV codes for Parquet (array of structs)
        if "cpv_codes" in data:
            data["cpv_codes"] = [
                {
                    "code": cpv["code"],
                    "description": cpv["description"],
                    "type": cpv["cpv_type"],
                    "value": float(cpv["value"]) if cpv.get("value") else None,
                }
                for cpv in data["cpv_codes"]
            ]

        # Flatten entities
        for entity_field in ["contracting_authorities", "contractors", "supplier_list"]:
            if entity_field in data:
                data[entity_field] = [
                    {
                        "name": e["name"],
                        "nipc": e.get("nipc"),
                        "country": e.get("country"),
                    }
                    for e in data[entity_field]
                ]

        return data
