# company_matcher_final_corrected.py
"""Simple company-tender matching system - VERSÃO FINAL CORRIGIDA"""

import pandas as pd
import numpy as np
from pathlib import Path
import sys

# SOLUÇÃO: Usar o diretório atual (Path.cwd()) como project_root
project_root = Path.cwd()
print(f"📁 Project root (diretório atual): {project_root}")

sys.path.insert(0, str(project_root))

class CompanyMatcher:
    """Match companies with relevant tenders."""
    
    def __init__(self):
        self.tenders_df = None
        self.companies_df = None
        
    def load_data(self):
        """Load tenders and company data."""
        try:
            # CAMINHOS RELATIVOS AO DIRETÓRIO ATUAL
            catalog_path = project_root / "data/gold/opportunity_catalog/opportunities.parquet"
            print(f"📂 Carregando catálogo: {catalog_path}")
            print(f"   Arquivo existe: {catalog_path.exists()}")
            
            if catalog_path.exists():
                self.tenders_df = pd.read_parquet(catalog_path)
                print(f"✅ Carregados {len(self.tenders_df)} tenders")
                print(f"   Colunas: {self.tenders_df.columns.tolist()}")
                
                if len(self.tenders_df) == 0:
                    print("⚠️  AVISO: Catálogo carregado mas vazio!")
                    return False
            else:
                print(f"❌ Erro: Catálogo não encontrado")
                print(f"   Diretório atual: {Path.cwd()}")
                print(f"   Conteúdo de data/gold/opportunity_catalog/:")
                catalog_dir = catalog_path.parent
                if catalog_dir.exists():
                    for f in catalog_dir.iterdir():
                        print(f"     - {f.name}")
                return False
            
            # CAMINHO RELATIVO PARA EMPRESAS
            companies_path = project_root / "data/companies/companies.csv"
            print(f"\n📂 Carregando empresas: {companies_path}")
            print(f"   Arquivo existe: {companies_path.exists()}")
            
            if companies_path.exists():
                self.companies_df = pd.read_csv(companies_path)
                print(f"✅ Carregadas {len(self.companies_df)} empresas")
            else:
                print("⚠️  Criando dados de exemplo de empresas...")
                self._create_sample_companies()
            
            return True
            
        except Exception as e:
            print(f"❌ Erro em load_data(): {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _create_sample_companies(self):
        """Create sample company data."""
        sample_companies = [
            {
                'company_id': 'COMP001',
                'company_name': 'Construtora Nacional Lda',
                'cpv_codes': '45210000-2;45220000-5;45230000-8',
                'location': 'Lisboa, Portugal',
                'min_budget': 50000,
                'max_budget': 5000000,
                'preferred_procedures': 'Concurso público;Concurso Limitado por Prévia Qualificação'
            },
            {
                'company_id': 'COMP002',
                'company_name': 'Tecnologia Informática SA',
                'cpv_codes': '72000000-5;48000000-8',
                'location': 'Porto, Portugal',
                'min_budget': 10000,
                'max_budget': 200000,
                'preferred_procedures': 'Ajuste Direto Regime Geral;Acordo Quadro'
            }
        ]
        
        self.companies_df = pd.DataFrame(sample_companies)
        companies_dir = project_root / "data/companies"
        
        # GARANTIR que o diretório existe (parents=True cria todos os diretórios necessários)
        print(f"   Criando diretório: {companies_dir}")
        companies_dir.mkdir(parents=True, exist_ok=True)
        
        companies_file = companies_dir / "companies.csv"
        self.companies_df.to_csv(companies_file, index=False)
        print(f"✅ Dados de exemplo criados em: {companies_file}")
    
    def match_for_company(self, company_id, max_recommendations=10):
        """Match tenders for a specific company."""
        if self.tenders_df is None or self.companies_df is None:
            print("Erro: Dados não carregados")
            return None
        
        company = self.companies_df[self.companies_df['company_id'] == company_id].iloc[0]
        
        # Converter strings separadas por ; em listas
        cpv_list = str(company['cpv_codes']).split(';') if pd.notna(company['cpv_codes']) else []
        proc_list = str(company['preferred_procedures']).split(';') if pd.notna(company['preferred_procedures']) else []
        
        # Filtrar por CPV
        cpv_matches = self._filter_by_cpv(cpv_list)
        
        # Filtrar por localização
        location_matches = self._filter_by_location(company['location'])
        
        # Filtrar por budget
        budget_matches = self._filter_by_budget(
            company['min_budget'], 
            company['max_budget']
        )
        
        # Filtrar por procedimento
        procedure_matches = self._filter_by_procedure(proc_list)
        
        # Combinar pontuações
        recommendations = self._score_tenders(
            cpv_matches, 
            location_matches, 
            budget_matches,
            procedure_matches
        )
        
        # Ordenar por pontuação
        recommendations = recommendations.sort_values('match_score', ascending=False)
        
        # Retornar top N
        return recommendations.head(max_recommendations)
    
    def _filter_by_cpv(self, cpv_codes):
        """Filter tenders by CPV codes."""
        scores = pd.Series(0, index=self.tenders_df.index)
        
        for cpv in cpv_codes:
            if isinstance(cpv, str):
                cpv_clean = cpv.strip()
                if cpv_clean:
                    matches = self.tenders_df['cpv_code'].astype(str).str.contains(cpv_clean, na=False)
                    scores[matches] += 3  # CPV match gets high score
        
        return scores
    
    def _filter_by_location(self, location):
        """Filter tenders by location."""
        scores = pd.Series(0, index=self.tenders_df.index)

        if pd.notna(location) and 'execution_location' in self.tenders_df.columns:
            location_lower = str(location).lower()
            matches = self.tenders_df['execution_location'].astype(str).str.lower().str.contains(
                location_lower, na=False
            )
            scores[matches] += 2

        return scores
    
    def _filter_by_budget(self, min_budget, max_budget):
        """Filter tenders by budget range."""
        scores = pd.Series(0, index=self.tenders_df.index)
        
        for idx, row in self.tenders_df.iterrows():
            price = row.get('contract_price')
            if pd.notna(price) and min_budget <= price <= max_budget:
                scores[idx] += 1
        
        return scores
    
    def _filter_by_procedure(self, procedures):
        """Filter tenders by procedure type."""
        scores = pd.Series(0, index=self.tenders_df.index)
        
        for proc in procedures:
            if isinstance(proc, str):
                proc_clean = proc.strip()
                if proc_clean:
                    matches = self.tenders_df['procedure_type'].astype(str).str.contains(
                        proc_clean, na=False, case=False
                    )
                    scores[matches] += 1
        
        return scores
    
    def _score_tenders(self, *score_series):
        """Combine all scores into final match score."""
        if not score_series:
            return pd.DataFrame()
        
        # Somar todas as pontuações
        total_scores = sum(score_series)
        
        # Criar DataFrame com resultados
        results = self.tenders_df.copy()
        results['match_score'] = total_scores
        
        # Adicionar colunas explicativas
        results = results[results['match_score'] > 0]  # Só mostrar com match positivo
        
        return results

def main():
    """Main matching function."""
    print("=" * 60)
    print("SISTEMA DE MATCHING EMPRESA-TENDER - VERSÃO FINAL")
    print("=" * 60)
    
    matcher = CompanyMatcher()
    if matcher.load_data():
        print("\n✅ Dados carregados com sucesso!")
        
        # Gerar recomendações para todas as empresas
        all_recommendations = []
        
        for company_id in matcher.companies_df['company_id'].unique():
            company_name = matcher.companies_df[matcher.companies_df['company_id'] == company_id]['company_name'].iloc[0]
            print(f"\n🔍 Gerando recomendações para: {company_name} ({company_id})")
            
            recs = matcher.match_for_company(company_id, max_recommendations=5)
            
            if recs is not None and len(recs) > 0:
                recs['company_id'] = company_id
                recs['company_name'] = company_name
                all_recommendations.append(recs)
                
                print(f"   ✅ {len(recs)} recomendações geradas")
                
                # Mostrar top 3 recomendações
                for i, (idx, row) in enumerate(recs.head(3).iterrows()):
                    title = str(row.get('contract_object', 'Sem título'))[:40]
                    score = row.get('match_score', 0)
                    price = row.get('contract_price', 'N/A')
                    cpv = row.get('cpv_code', 'N/A')
                    print(f"   {i+1}. {title}...")
                    print(f"      Score: {score}, Preço: {price}, CPV: {cpv}")
            else:
                print(f"   ⚠️  Nenhuma recomendação encontrada")
        
        # Salvar todas as recomendações
        if all_recommendations:
            final_recs = pd.concat(all_recommendations, ignore_index=True)
            
            output_dir = project_root / "data/gold/company_recommendations"
            print(f"\n💾 Salvando recomendações em: {output_dir}")
            output_dir.mkdir(parents=True, exist_ok=True)
            
            output_path = output_dir / "recommendations.parquet"
            final_recs.to_parquet(output_path, index=False)
            
            print(f"✅ Recomendações salvas: {output_path}")
            print(f"   Total: {len(final_recs)} recomendações")
            
            # Resumo por empresa
            print(f"\n📊 Resumo final por empresa:")
            for company_id in matcher.companies_df['company_id'].unique():
                company_name = matcher.companies_df[matcher.companies_df['company_id'] == company_id]['company_name'].iloc[0]
                company_recs = final_recs[final_recs['company_id'] == company_id]
                print(f"   • {company_name}: {len(company_recs)} recomendações")
        else:
            print("\n⚠️  Nenhuma recomendação gerada")
    
    print("\n" + "=" * 60)
    print("✅ SISTEMA DE MATCHING CONCLUÍDO")
    print("=" * 60)

if __name__ == "__main__":
    main()