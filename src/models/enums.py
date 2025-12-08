"""Enumerations for tender data model fields."""

from enum import Enum


class ProcedureType(str, Enum):
    """Types of procurement procedures (BASE.gov.pt)."""

    # Direct award procedures
    AJUSTE_DIRETO_REGIME_GERAL = "Ajuste Direto Regime Geral"
    AJUSTE_DIRETO_SIMPLIFICADO = "Ajuste Direto Simplificado"
    AJUSTE_DIRETO_COM_PUBLICACAO = "Ajuste Direto com Publicação"

    # Consultations
    CONSULTA_PREVIA = "Consulta Prévia"
    CONSULTA_PREVIA_SIMPLIFICADA = "Consulta Prévia Simplificada"

    # Open procedures
    CONCURSO_PUBLICO = "Concurso público"
    CONCURSO_LIMITADO_POR_PREVIO = "Concurso Limitado por Prévia Qualificação"

    # Framework agreements
    ACORDO_QUADRO = "Acordo Quadro"
    ACORDO_QUADRO_ART_258 = "Ao abrigo de acordo-quadro (art.º 258.º)"
    ACORDO_QUADRO_ART_259 = "Ao abrigo de acordo-quadro (art.º 259.º)"

    # Special procedures
    DIALOGO_CONCORRENCIAL = "Diálogo Concorrencial"
    PROCEDIMENTO_NEGOCIACAO = "Procedimento de Negociação"
    PARCERIA_INOVACAO = "Parceria para a Inovação"

    # Exclusions and special sectors
    CONTRATACAO_EXCLUIDA_II = "Contratação excluída II"
    SETORES_ESPECIAIS_ISENCAO_II = "Setores especiais – isenção parte II"

    # Other
    OTHER = "Outro"
    UNKNOWN = "Desconhecido"


class ContractType(str, Enum):
    """Types of contracts."""

    AQUISICAO_BENS_MOVEIS = "Aquisição de bens móveis"
    AQUISICAO_SERVICOS = "Aquisição de serviços"
    LOCACAO_BENS_MOVEIS = "Locação de bens móveis"
    EMPREITADA_OBRAS_PUBLICAS = "Empreitada de obras públicas"
    CONCESSAO_OBRAS_PUBLICAS = "Concessão de obras públicas"
    CONCESSAO_SERVICOS_PUBLICOS = "Concessão de serviços públicos"
    SOCIEDADE = "Sociedade"
    OTHER = "Outro"


class ContractState(str, Enum):
    """Contract execution states."""

    # Active states
    PUBLICADO = "Publicado"
    EM_EXECUCAO = "Em execução"

    # Closed states
    CONCLUIDO = "Concluído"
    EXTINTO = "Extinto"
    RESCINDIDO = "Rescindido"
    CADUCADO = "Caducado"

    # Other
    NAO_APLICAVEL = "Não aplicável"
    UNKNOWN = "Desconhecido"


class CPVType(str, Enum):
    """CPV (Common Procurement Vocabulary) classification type."""

    PRINCIPAL = "Principal"
    COMPLEMENTAR = "Complementar"
    SECONDARY = "Secundário"


class Regime(str, Enum):
    """Legal regime governing the procurement."""

    CCP = "Código dos Contratos Públicos ( DL 111-B/2017 )"
    CCP_OLD = "Código dos Contratos Públicos (anterior)"
    SECTORES_ESPECIAIS = "Sectores Especiais"
    OTHER = "Outro"
    UNKNOWN = "Desconhecido"


class TenderSource(str, Enum):
    """Source platforms for tender data."""

    # Portuguese platforms
    BASE = "BASE.gov.pt"
    VORTAL_GOV = "VORTAL GOV"
    ACING_GOV = "AcinGov"
    ANO_GOV = "AnoGov"
    COMPRAS_PT = "ComprasPT"

    # European platforms
    EU_TED = "EU Tenders (TED)"
    OPEN_TENDER_FRANCE = "Open Tender France"
    AMT = "AMT"

    # Partner data
    PARTNER_TEAM = "Partner Team"

    # Other
    OTHER = "Other"
