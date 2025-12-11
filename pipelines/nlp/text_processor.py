# run_nlp_final.py
import re
import pandas as pd
from pathlib import Path
from collections import Counter
import json

def run_nlp_analysis():
    """Executa análise NLP e garante que os arquivos são salvos"""
    
    print("=" * 60)
    print("NLP ANALYSIS - GARANTIDO")
    print("=" * 60)
    
    # 1. Configurar caminhos ABSOLUTOS
    base_dir = Path.cwd()
    print(f"📁 Diretório base: {base_dir}")
    print(f"📁 Diretório atual absoluto: {base_dir.absolute()}")
    
    # 2. Caminho do catálogo
    catalog_path = base_dir / "data/gold/opportunity_catalog/opportunities.parquet"
    print(f"\n📂 Carregando catálogo: {catalog_path}")
    print(f"   Existe: {catalog_path.exists()}")
    
    if not catalog_path.exists():
        print("❌ ERRO: Catálogo não encontrado!")
        # Listar o que temos
        print("\n📁 Conteúdo de data/gold/:")
        for item in (base_dir / "data/gold").rglob("*"):
            print(f"  - {item.relative_to(base_dir)}")
        return
    
    # 3. Carregar dados
    df = pd.read_parquet(catalog_path)
    print(f"✅ Carregados {len(df)} tenders")
    
    # 4. Criar diretório de saída GARANTIDO
    output_dir = base_dir / "data/gold/dashboards/NLP"
    print(f"\n📁 Criando diretório de saída: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"✅ Diretório criado com sucesso!")
    
    # 5. Processar cada tender
    print(f"\n🔍 Processando análise NLP de {len(df)} tenders...")
    
    results = []
    all_keywords = []
    
    for idx, row in df.iterrows():
        tender_id = str(row.get('source_id', f'tender_{idx}'))
        text = str(row.get('contract_object', ''))
        
        if not text or len(text) < 10:
            continue
        
        # Métricas básicas
        word_count = len(text.split())
        char_count = len(text)
        
        # Extrair keywords
        words = re.findall(r'\b[a-z]{4,}\b', text.lower())
        stopwords = {'para', 'com', 'que', 'uma', 'para', 'como', 'mais', 'mas', 'por'}
        keywords = [w for w in words if w not in stopwords]
        
        # Adicionar às keywords totais
        all_keywords.extend(keywords[:5])  # Limitar a 5 por tender
        
        # Categorização simples
        categories = {}
        text_lower = text.lower()
        
        category_keywords = {
            'Construção': ['construção', 'obra', 'edifício', 'engenharia', 'arquitetura', 'infraestrutura'],
            'Tecnologia': ['informática', 'software', 'hardware', 'ti', 'tecnologia', 'sistema', 'computador'],
            'Serviços': ['serviço', 'manutenção', 'formação', 'consultoria', 'limpeza'],
            'Saúde': ['hospital', 'médico', 'saúde', 'equipamento', 'medicamento'],
            'Educação': ['escola', 'universidade', 'educação', 'formação', 'curso']
        }
        
        for category, keywords_list in category_keywords.items():
            score = sum(1 for kw in keywords_list if kw in text_lower)
            if score > 0:
                categories[category] = score
        
        if not categories:
            categories['Outros'] = 1
            primary_category = 'Outros'
        else:
            primary_category = max(categories.items(), key=lambda x: x[1])[0]
        
        results.append({
            'tender_id': tender_id,
            'title': text[:100],  # Primeiros 100 caracteres
            'word_count': int(word_count),
            'char_count': int(char_count),
            'primary_category': primary_category,
            'keywords': keywords[:5],  # Top 5 keywords
            'category_scores': categories
        })
    
    # 6. Criar DataFrame
    nlp_df = pd.DataFrame(results)
    print(f"✅ {len(nlp_df)} tenders processados com sucesso")
    
    # 7. Salvar como Parquet
    output_parquet = output_dir / "nlp_analysis_final.parquet"
    nlp_df.to_parquet(output_parquet, index=False)
    print(f"💾 Dados NLP salvos: {output_parquet}")
    print(f"   Tamanho: {output_parquet.stat().st_size / 1024:.1f} KB")
    
    # 8. Gerar relatório
    print(f"\n📊 Gerando relatório de análise...")
    
    # Top keywords
    keyword_counts = Counter(all_keywords)
    top_keywords = [{"keyword": kw, "count": int(cnt)} for kw, cnt in keyword_counts.most_common(10)]
    
    # Distribuição de categorias
    category_dist = nlp_df['primary_category'].value_counts().to_dict()
    category_dist = {str(k): int(v) for k, v in category_dist.items()}
    
    # Estatísticas de tamanho
    word_stats = {
        "total_words": int(nlp_df['word_count'].sum()),
        "avg_words_per_tender": float(nlp_df['word_count'].mean()),
        "total_chars": int(nlp_df['char_count'].sum()),
        "avg_chars_per_tender": float(nlp_df['char_count'].mean()),
        "tenders_by_length": {
            "short_under_10": int(len(nlp_df[nlp_df['word_count'] < 10])),
            "medium_10_30": int(len(nlp_df[(nlp_df['word_count'] >= 10) & (nlp_df['word_count'] < 30)])),
            "long_over_30": int(len(nlp_df[nlp_df['word_count'] >= 30]))
        }
    }
    
    report = {
        "metadata": {
            "generated_at": pd.Timestamp.now().isoformat(),
            "total_tenders_analyzed": int(len(nlp_df)),
            "catalog_source": str(catalog_path)
        },
        "word_statistics": word_stats,
        "top_keywords": top_keywords,
        "category_distribution": category_dist,
        "sample_tenders": []
    }
    
    # Adicionar amostra de tenders
    for i in range(min(5, len(nlp_df))):
        row = nlp_df.iloc[i]
        report["sample_tenders"].append({
            "tender_id": row['tender_id'],
            "title_preview": row['title'],
            "word_count": int(row['word_count']),
            "primary_category": row['primary_category'],
            "keywords": row['keywords']
        })
    
    # 9. Salvar relatório JSON
    report_path = output_dir / "nlp_report_final.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    
    print(f"📄 Relatório JSON salvo: {report_path}")
    
    # 10. Mostrar resumo
    print(f"\n" + "=" * 60)
    print("📈 RESUMO DA ANÁLISE NLP")
    print("=" * 60)
    print(f"• Tenders analisados: {len(nlp_df)}")
    print(f"• Palavras totais: {word_stats['total_words']:,}")
    print(f"• Média palavras/tender: {word_stats['avg_words_per_tender']:.1f}")
    
    print(f"\n🔑 TOP 5 KEYWORDS:")
    for i, item in enumerate(top_keywords[:5]):
        print(f"  {i+1}. {item['keyword']}: {item['count']} tenders")
    
    print(f"\n🏷️  DISTRIBUIÇÃO DE CATEGORIAS:")
    for category, count in list(category_dist.items())[:5]:
        print(f"  • {category}: {count} tenders")
    
    print(f"\n📁 ARQUIVOS SALVOS:")
    print(f"  1. {output_parquet.relative_to(base_dir)}")
    print(f"  2. {report_path.relative_to(base_dir)}")
    
    print(f"\n" + "=" * 60)
    print("✅ ANÁLISE NLP CONCLUÍDA COM SUCESSO!")
    print("=" * 60)

if __name__ == "__main__":
    run_nlp_analysis()