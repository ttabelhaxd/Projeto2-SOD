"""Simple company-tender matching system."""

import pandas as pd
import numpy as np
from pathlib import Path
import sys

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

class CompanyMatcher:
    """Match companies with relevant tenders."""
    
    def __init__(self):
        self.tenders_df = None
        self.companies_df = None
        
    def load_data(self):
        """Load tenders and company data."""
        # Carregar catálogo de oportunidades
        catalog_path = project_root / "data/gold/opportunity_catalog/opportunities.parquet"
        if catalog_path.exists():
            self.tenders_df = pd.read_parquet(catalog_path)
            print(f"Carregados {len(self.tenders_df)} tenders")
        else:
            print("Erro: Catálogo de oportunidades não encontrado")
            return False
        
        # Carregar dados de empresas (exemplo)
        companies_path = project_root / "data/companies/companies.csv"
        if companies_path.exists():
            self.companies_df = pd.read_csv(companies_path)
        else:
            # Criar dados de exemplo
            self._create_sample_companies()
        
        return True
    
    def _create_sample_companies(self):
        """Create sample company data."""
        sample_companies = [
            {
                'company_id': 'COMP001',
                'company_name': 'Construtora Nacional Lda',
                'cpv_codes': ['45210000-2', '45220000-5', '45230000-8'],
                'location': 'Lisboa, Portugal',
                'min_budget': 50000,
                'max_budget': 5000000,
                'preferred_procedures': ['Concurso público', 'Concurso Limitado por Prévia Qualificação']
            },
            {
                'company_id': 'COMP002',
                'company_name': 'Tecnologia Informática SA',
                'cpv_codes': ['72000000-5', '48000000-8'],
                'location': 'Porto, Portugal',
                'min_budget': 10000,
                'max_budget': 200000,
                'preferred_procedures': ['Ajuste Direto Regime Geral', 'Acordo Quadro']
            }
        ]
        
        self.companies_df = pd.DataFrame(sample_companies)
        companies_dir = project_root / "data/companies"
        companies_dir.mkdir(exist_ok=True)
        self.companies_df.to_csv(companies_dir / "companies.csv", index=False)
        print("Dados de exemplo de empresas criados")
    
    def match_for_company(self, company_id, max_recommendations=10):
        """Match tenders for a specific company."""
        if self.tenders_df is None or self.companies_df is None:
            print("Erro: Dados não carregados")
            return None
        
        company = self.companies_df[self.companies_df['company_id'] == company_id].iloc[0]
        
        # Filtrar por CPV
        cpv_matches = self._filter_by_cpv(company['cpv_codes'])
        
        # Filtrar por localização
        location_matches = self._filter_by_location(company['location'])
        
        # Filtrar por budget
        budget_matches = self._filter_by_budget(
            company['min_budget'], 
            company['max_budget']
        )
        
        # Filtrar por procedimento
        procedure_matches = self._filter_by_procedure(company['preferred_procedures'])
        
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
                matches = self.tenders_df['cpv_code'].astype(str).str.contains(cpv, na=False)
                scores[matches] += 3  # CPV match gets high score
        
        return scores
    
    def _filter_by_location(self, location):
        """Filter tenders by location."""
        scores = pd.Series(0, index=self.tenders_df.index)
        
        if pd.notna(location):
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
            matches = self.tenders_df['procedure_type'].astype(str).str.contains(
                str(proc), na=False, case=False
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
    print("Iniciando sistema de matching empresa-tender...")
    
    matcher = CompanyMatcher()
    if matcher.load_data():
        # Gerar recomendações para todas as empresas
        all_recommendations = []
        
        for company_id in matcher.companies_df['company_id'].unique():
            print(f"\nGerando recomendações para empresa {company_id}...")
            recs = matcher.match_for_company(company_id, max_recommendations=5)
            
            if recs is not None and len(recs) > 0:
                recs['company_id'] = company_id
                all_recommendations.append(recs)
                
                print(f"  {len(recs)} recomendações geradas")
                for i, (idx, row) in enumerate(recs.iterrows()):
                    print(f"  {i+1}. {row['contract_object'][:50]}... (score: {row['match_score']})")
        
        # Salvar todas as recomendações
        if all_recommendations:
            final_recs = pd.concat(all_recommendations, ignore_index=True)
            
            output_dir = project_root / "data/gold/company_recommendations"
            output_dir.mkdir(parents=True, exist_ok=True)
            
            output_path = output_dir / "recommendations.parquet"
            final_recs.to_parquet(output_path, index=False)
            
            print(f"\n✅ Recomendações salvas: {output_path}")
            print(f"   Total: {len(final_recs)} recomendações para {len(matcher.companies_df)} empresas")
        else:
            print("\n⚠️  Nenhuma recomendação gerada")
    
    print("\n✅ Sistema de matching concluído")

if __name__ == "__main__":
    main()