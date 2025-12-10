"""Basic NLP processing for tender text analysis."""

import re
import pandas as pd
from pathlib import Path
import sys
from typing import List, Dict, Tuple
from collections import Counter
import json

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

class TextProcessor:
    """Process and analyze tender text data."""
    
    def __init__(self):
        self.stopwords_pt = self._load_portuguese_stopwords()
        
    def _load_portuguese_stopwords(self) -> set:
        """Load Portuguese stopwords."""
        stopwords = {
            'a', 'o', 'e', 'de', 'do', 'da', 'em', 'para', 'com', 'que',
            'se', 'por', 'no', 'na', 'os', 'as', 'um', 'uma', 'uns', 'umas',
            'ao', 'à', 'dos', 'das', 'nas', 'nos', 'pelo', 'pela', 'pelos', 'pelas',
            'este', 'esta', 'estes', 'estas', 'esse', 'essa', 'esses', 'essas',
            'aquele', 'aquela', 'aqueles', 'aquelas', 'meu', 'minha', 'meus', 'minhas'
        }
        return stopwords
    
    def extract_keywords(self, text: str, top_n: int = 10) -> List[Tuple[str, int]]:
        """Extract keywords from text."""
        if not isinstance(text, str):
            return []
        
        # Limpar texto
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)  # Remover pontuação
        text = re.sub(r'\d+', ' ', text)      # Remover números
        
        # Tokenizar
        words = text.split()
        
        # Remover stopwords e palavras muito curtas
        words = [w for w in words if w not in self.stopwords_pt and len(w) > 3]
        
        # Contar frequência
        word_counts = Counter(words)
        
        # Retornar top N
        return word_counts.most_common(top_n)
    
    def categorize_tender_by_keywords(self, text: str) -> Dict[str, float]:
        """Categorize tender based on keyword analysis."""
        if not isinstance(text, str):
            return {"Unknown": 1.0}
        
        text_lower = text.lower()
        
        categories = {
            "Construção": ['construção', 'obra', 'edifício', 'engenharia', 'arquitetura', 
                          'infraestrutura', 'estrada', 'ponte', 'túnel'],
            "Tecnologia": ['informática', 'software', 'hardware', 'ti', 'tecnologia',
                          'sistema', 'computador', 'servidor', 'rede'],
            "Saúde": ['hospital', 'médico', 'saúde', 'equipamento médico', 'medicamento',
                     'enfermagem', 'laboratório', 'clínica'],
            "Educação": ['escola', 'universidade', 'educação', 'formação', 'curso',
                        'material didático', 'professor', 'aluno'],
            "Transporte": ['transporte', 'veículo', 'automóvel', 'caminhão', 'ônibus',
                          'logística', 'frota', 'manutenção veicular'],
            "Limpeza": ['limpeza', 'higiene', 'sanitização', 'faxina', 'conservação',
                       'jardinagem', 'manutenção predial']
        }
        
        scores = {}
        total_score = 0
        
        for category, keywords in categories.items():
            score = 0
            for keyword in keywords:
                if keyword in text_lower:
                    score += 1
            
            if score > 0:
                scores[category] = score
                total_score += score
        
        # Normalizar scores
        if total_score > 0:
            for category in scores:
                scores[category] = scores[category] / total_score
        else:
            scores["Outros"] = 1.0
        
        return scores
    
    def process_tenders_catalog(self):
        """Process all tenders in the catalog for NLP analysis."""
        catalog_path = project_root / "data/gold/opportunity_catalog/opportunities.parquet"
        if not catalog_path.exists():
            print("Erro: Catálogo não encontrado")
            return
        
        df = pd.read_parquet(catalog_path)
        
        nlp_results = []
        
        for idx, row in df.iterrows():
            tender_id = row['source_id']
            text = str(row.get('contract_object', ''))
            
            if not text or len(text) < 10:
                continue
            
            # Extrair keywords
            keywords = self.extract_keywords(text, top_n=5)
            
            # Categorizar
            categories = self.categorize_tender_by_keywords(text)
            
            # Calcular métricas básicas
            word_count = len(text.split())
            char_count = len(text)
            avg_word_length = char_count / word_count if word_count > 0 else 0
            
            nlp_results.append({
                'tender_id': tender_id,
                'keywords': [kw[0] for kw in keywords],
                'keyword_scores': [kw[1] for kw in keywords],
                'categories': categories,
                'primary_category': max(categories.items(), key=lambda x: x[1])[0] if categories else "Unknown",
                'word_count': word_count,
                'char_count': char_count,
                'avg_word_length': round(avg_word_length, 2)
            })
        
        # Criar DataFrame
        nlp_df = pd.DataFrame(nlp_results)
        
        # Salvar resultados
        output_dir = project_root / "data/gold/dashboards/NLP"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        output_path = output_dir / "nlp_analysis.parquet"
        nlp_df.to_parquet(output_path, index=False)
        
        # Gerar relatório agregado
        self._generate_nlp_report(nlp_df, output_dir)
        
        print(f"✅ Análise NLP concluída: {len(nlp_df)} tenders processados")
        print(f"   Resultados salvos: {output_path}")
        
        return nlp_df
    
    def _generate_nlp_report(self, nlp_df: pd.DataFrame, output_dir: Path):
        """Generate NLP analysis report."""
        report = {
            "summary": {
                "total_tenders_analyzed": len(nlp_df),
                "total_words": nlp_df['word_count'].sum(),
                "avg_words_per_tender": nlp_df['word_count'].mean(),
                "avg_chars_per_tender": nlp_df['char_count'].mean()
            },
            "top_keywords": self._get_top_keywords(nlp_df),
            "category_distribution": self._get_category_distribution(nlp_df),
            "tenders_by_word_count": {
                "short_under_10": len(nlp_df[nlp_df['word_count'] < 10]),
                "medium_10_50": len(nlp_df[(nlp_df['word_count'] >= 10) & (nlp_df['word_count'] < 50)]),
                "long_over_50": len(nlp_df[nlp_df['word_count'] >= 50])
            }
        }
        
        report_path = output_dir / "nlp_report.json"
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"📊 Relatório NLP salvo: {report_path}")
    
    def _get_top_keywords(self, nlp_df: pd.DataFrame, top_n: int = 20) -> List[Dict]:
        """Get top keywords across all tenders."""
        all_keywords = []
        for keywords in nlp_df['keywords']:
            if isinstance(keywords, list):
                all_keywords.extend(keywords)
        
        keyword_counts = Counter(all_keywords)
        return [{"keyword": kw, "count": cnt} for kw, cnt in keyword_counts.most_common(top_n)]
    
    def _get_category_distribution(self, nlp_df: pd.DataFrame) -> Dict:
        """Get category distribution."""
        return nlp_df['primary_category'].value_counts().to_dict()

def main():
    """Main NLP processing function."""
    print("=" * 60)
    print("NLP TEXT PROCESSING FOR TENDERS")
    print("=" * 60)
    
    processor = TextProcessor()
    
    print("🔍 Processando catálogo de oportunidades...")
    nlp_df = processor.process_tenders_catalog()
    
    if nlp_df is not None and len(nlp_df) > 0:
        print("\n📊 Estatísticas:")
        print(f"   • Tenders processados: {len(nlp_df)}")
        print(f"   • Palavras totais: {nlp_df['word_count'].sum():,}")
        print(f"   • Média palavras/tender: {nlp_df['word_count'].mean():.1f}")
        
        # Mostrar top keywords
        print("\n🔑 Top 5 keywords mais frequentes:")
        all_keywords = []
        for keywords in nlp_df['keywords'].head():
            if keywords:
                all_keywords.extend(keywords[:3])
        
        keyword_counts = Counter(all_keywords)
        for kw, cnt in keyword_counts.most_common(5):
            print(f"   • {kw}: {cnt} tenders")
    
    print("\n✅ Processamento NLP concluído!")

if __name__ == "__main__":
    main()