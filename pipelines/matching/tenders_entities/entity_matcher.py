"""Entity matching and normalization across sources."""

import pandas as pd
import numpy as np
from pathlib import Path
import re
import json
import sys
from difflib import SequenceMatcher

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

def similar(a: str, b: str) -> float:
    """Calculate string similarity ratio."""
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()

class EntityMatcher:
    """Match and normalize entity names across different sources."""
    
    def __init__(self):
        self.entity_cache = {}
        self.match_threshold = 0.85
        
    def load_entities_from_catalog(self):
        """Load all entities from the opportunity catalog."""
        catalog_path = project_root / "data/gold/opportunity_catalog/opportunities.parquet"
        if not catalog_path.exists():
            print("Erro: Catálogo de oportunidades não encontrado")
            return pd.DataFrame()
        
        df = pd.read_parquet(catalog_path)
        
        # Extrair todas as autoridades contratantes únicas
        authorities = df['contracting_authority'].dropna().unique()
        
        # Extrair todos os contratantes únicos
        contractors = df['contractor'].dropna().unique()
        
        # Combinar e remover duplicados
        all_entities = np.unique(np.concatenate([authorities, contractors]))
        
        # Criar DataFrame
        entities_df = pd.DataFrame({
            'original_name': all_entities,
            'normalized_name': all_entities,
            'entity_type': self._infer_entity_type(all_entities),
            'source_count': 1,
            'confidence': 1.0
        })
        
        return entities_df
    
    def _infer_entity_type(self, entities):
        """Infer entity type from name patterns."""
        entity_types = []
        
        for entity in entities:
            if not isinstance(entity, str):
                entity_types.append('Unknown')
                continue
                
            entity_lower = entity.lower()
            
            if any(word in entity_lower for word in ['câmara', 'município', 'municipal', 'cm ']):
                entity_types.append('Município')
            elif any(word in entity_lower for word in ['ministério', 'secretaria', 'governo']):
                entity_types.append('Governo')
            elif any(word in entity_lower for word in ['hospital', 'centro hospitalar', 'saúde']):
                entity_types.append('Saúde')
            elif any(word in entity_lower for word in ['escola', 'universidade', 'faculdade', 'educação']):
                entity_types.append('Educação')
            elif any(word in entity_lower for word in ['empresa', 'ltd', 'lda', 'sa', 'limitada']):
                entity_types.append('Empresa')
            else:
                entity_types.append('Outro')
        
        return entity_types
    
    def normalize_entity_names(self, entities_df):
        """Normalize entity names using pattern matching."""
        print(f"Normalizando {len(entities_df)} entidades...")
        
        # Ordenar por nome para processamento consistente
        entities_df = entities_df.sort_values('original_name')
        
        # Dicionário de mapeamento de normalização
        normalization_map = {}
        normalized_names = []
        
        for idx, row in entities_df.iterrows():
            entity = str(row['original_name']).strip()
            
            # Verificar se já normalizamos uma entidade similar
            found_match = False
            for norm_name, norm_info in normalization_map.items():
                if similar(entity, norm_info['example']) >= self.match_threshold:
                    normalized_names.append(norm_name)
                    normalization_map[norm_name]['count'] += 1
                    found_match = True
                    break
            
            if not found_match:
                # Esta é uma nova entidade
                normalized_names.append(entity)
                normalization_map[entity] = {
                    'example': entity,
                    'count': 1,
                    'type': row['entity_type']
                }
        
        entities_df['normalized_name'] = normalized_names
        entities_df['match_count'] = entities_df['normalized_name'].map(
            lambda x: normalization_map[x]['count'] if x in normalization_map else 1
        )
        
        return entities_df, normalization_map
    
    def apply_normalization_to_catalog(self):
        """Apply entity normalization to the opportunity catalog."""
        catalog_path = project_root / "data/gold/opportunity_catalog/opportunities.parquet"
        if not catalog_path.exists():
            print("Erro: Catálogo não encontrado")
            return
        
        df = pd.read_parquet(catalog_path)
        
        # Carregar mapeamento de normalização
        entities_df, normalization_map = self.normalize_entity_names(
            self.load_entities_from_catalog()
        )
        
        # Criar dicionário de mapeamento
        norm_dict = dict(zip(entities_df['original_name'], entities_df['normalized_name']))
        
        # Aplicar normalização às colunas de entidades
        df['contracting_authority_normalized'] = df['contracting_authority'].map(
            lambda x: norm_dict.get(x, x) if pd.notna(x) else x
        )
        
        df['contractor_normalized'] = df['contractor'].map(
            lambda x: norm_dict.get(x, x) if pd.notna(x) else x
        )
        
        # Salvar versão normalizada
        normalized_path = catalog_path.parent / "opportunities_normalized.parquet"
        df.to_parquet(normalized_path, index=False)
        
        # Salvar mapeamento
        mapping_path = catalog_path.parent / "entity_mapping.json"
        with open(mapping_path, 'w', encoding='utf-8') as f:
            json.dump(normalization_map, f, indent=2, ensure_ascii=False, default=str)
        
        print(f"✅ Catalog normalizado salvo: {normalized_path}")
        print(f"   Mapeamento salvo: {mapping_path}")
        print(f"   Entidades únicas antes: {len(entities_df)}")
        print(f"   Entidades únicas depois: {len(normalization_map)}")
        
        return df

def main():
    """Main entity matching function."""
    print("=" * 60)
    print("ENTITY MATCHING AND NORMALIZATION")
    print("=" * 60)
    
    matcher = EntityMatcher()
    
    # Carregar entidades
    entities_df = matcher.load_entities_from_catalog()
    if len(entities_df) == 0:
        print("❌ Nenhuma entidade encontrada")
        return
    
    print(f"🔍 Encontradas {len(entities_df)} entidades únicas")
    
    # Normalizar nomes
    normalized_df, mapping = matcher.normalize_entity_names(entities_df)
    
    # Salvar relatório
    report = {
        "total_entities": len(entities_df),
        "unique_normalized": len(mapping),
        "reduction_percentage": round((1 - len(mapping)/len(entities_df)) * 100, 2),
        "entity_types_distribution": normalized_df['entity_type'].value_counts().to_dict(),
        "top_entities": normalized_df['normalized_name'].value_counts().head(10).to_dict()
    }
    
    report_path = project_root / "data/gold/entity_normalization_report.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    
    print(f"📊 Relatório salvo: {report_path}")
    
    # Aplicar ao catálogo
    print("\n🔄 Aplicando normalização ao catálogo...")
    matcher.apply_normalization_to_catalog()
    
    print("\n✅ Normalização de entidades concluída!")

if __name__ == "__main__":
    main()