#!/bin/bash

echo "========================================="
echo "E-PROCUREMENT PIPELINE - EXECUÇÃO COMPLETA"
echo "========================================="

# Parse command-line arguments for custom limits
TED_LIMIT=${1:-100}      # Default: 100 notices
BASE_PAGES=${2:-10}      # Default: 10 pages
QUERY=${3:-construction} # Default: construction

echo ""
echo "⚙️  Configuração:"
echo "   • TED API limit: $TED_LIMIT notices"
echo "   • BASE pages: $BASE_PAGES pages (≈$((BASE_PAGES * 25)) items)"
echo "   • Query: '$QUERY'"
echo ""

echo "🔧 1. Ingestão de dados..."
uv run python pipelines/ingestion/ingest_all_sources.py --ted-limit "$TED_LIMIT" --base-pages "$BASE_PAGES" --query "$QUERY"

echo ""
echo "📈 2. Processar os dados..."
uv run python pipelines/ingestion/process_partner_data.py

echo ""
echo "🔄 3. Bronze → Silver..."
uv run python pipelines/transform/bronze_to_silver.py

echo ""
echo "✨ 4. Silver → Gold..."
uv run python pipelines/transform/silver_to_gold.py

echo ""
echo "🔍 5. Deduplicação de tenders..."
uv run python pipelines/matching/tenders/deduplicate_tenders.py

echo ""
echo "🤝 6. Sistema de recomendação..."
uv run python pipelines/recommendation/company_matcher.py

echo ""
echo "🖨️ 7. Processador de texto..."
uv run python pipelines/nlp/text_processor.py

echo ""
echo "✅  8. Validar o schema..."
uv run python pipelines/validation/schema_validator.py

echo ""
echo "📊 9. Iniciando dashboard..."
echo "   Acesse: http://localhost:8501"
uv run streamlit run dashboard/app.py