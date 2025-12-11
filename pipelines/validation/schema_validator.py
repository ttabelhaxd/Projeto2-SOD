"""Schema validation for data quality checks - CORRIGIDO."""

import pandas as pd
import json
from pathlib import Path
import sys
from typing import Dict, List, Any

project_root = Path(__file__).parent.parent.parent  # adjust number of parents to reach Projeto2-SOD
sys.path.insert(0, str(project_root))

class SchemaValidator:
    """Validate data schemas across layers - CORRIGIDO."""
    
    def __init__(self):
        self.expected_schemas = self._load_expected_schemas()
        
    def _load_expected_schemas(self) -> Dict:
        """Load expected schemas for each layer - ATUALIZADO com schema real."""
        return {
            "silver": {
                "required_columns": [
                    "source", "source_id", "contract_object", "procedure_type",
                    "contracting_authorities", "contractors", "cpv_codes", "contract_price",
                    "publication_date", "state", "currency", "extracted_at"
                ],
                "column_types": {
                    "source": "object",
                    "source_id": "object", 
                    "contract_object": "object",
                    "procedure_type": "object",
                    "contracting_authorities": "object",  # Agora é plural
                    "contractors": "object",  # Agora é plural
                    "cpv_codes": "object",  # Agora é plural
                    "contract_price": "float64",
                    "publication_date": "datetime64[ns]",
                    "state": "object",
                    "currency": "object",
                    "extracted_at": "datetime64[ns]"
                }
            },
            "gold_catalog": {
                "required_columns": [
                    "source", "source_id", "contract_object", "procedure_type",
                    "contracting_authority", "contractor", "cpv_code", "contract_price",
                    "currency", "publication_date", "state"
                ],
                "column_types": {
                    "source": "object",
                    "source_id": "object",
                    "contract_object": "object", 
                    "procedure_type": "object",
                    "contracting_authority": "object",  # Gold usa singular
                    "contractor": "object",  # Gold usa singular
                    "cpv_code": "object",  # Gold usa singular
                    "contract_price": "float64",
                    "currency": "object",
                    "publication_date": "datetime64[ns]",
                    "state": "object"
                }
            }
        }
    
    def validate_silver_layer(self) -> Dict:
        """Validate Silver layer schema."""
        silver_path = project_root / "data/silver/tenders/all_sources.parquet"
        
        if not silver_path.exists():
            return {
                "status": "error",
                "message": f"Silver layer file not found: {silver_path}",
                "valid": False
            }
        
        try:
            df = pd.read_parquet(silver_path)
            return self._validate_dataframe(df, "silver", silver_path)
        except Exception as e:
            return {
                "status": "error",
                "message": f"Error reading silver layer: {str(e)}",
                "valid": False
            }
    
    def validate_gold_layer(self) -> Dict:
        """Validate Gold layer schemas."""
        results = {}
        
        # Validar catálogo de oportunidades
        catalog_path = project_root / "data/gold/opportunity_catalog/opportunities.parquet"
        if catalog_path.exists():
            try:
                df = pd.read_parquet(catalog_path)
                results["catalog"] = self._validate_dataframe(df, "gold_catalog", catalog_path)
            except Exception as e:
                results["catalog"] = {
                    "status": "error",
                    "message": f"Error reading catalog: {str(e)}",
                    "valid": False
                }
        else:
            results["catalog"] = {
                "status": "error",
                "message": f"Catalog file not found: {catalog_path}",
                "valid": False
            }
        
        # Validar métricas
        metrics_path = project_root / "data/gold/metrics/summary_stats.parquet"
        if metrics_path.exists():
            try:
                df = pd.read_parquet(metrics_path)
                results["metrics"] = self._validate_metrics(df, metrics_path)
            except Exception as e:
                results["metrics"] = {
                    "status": "error", 
                    "message": f"Error reading metrics: {str(e)}",
                    "valid": False
                }
        else:
            results["metrics"] = {
                "status": "warning",
                "message": f"Metrics file not found: {metrics_path}",
                "valid": True  # Não é obrigatório
            }
        
        return results
    
    def _validate_dataframe(self, df: pd.DataFrame, schema_name: str, file_path: Path) -> Dict:
        """Validate a DataFrame against expected schema - MELHORADO."""
        schema = self.expected_schemas.get(schema_name, {})
        required_columns = schema.get("required_columns", [])
        column_types = schema.get("column_types", {})
        
        validation_result = {
            "file": file_path.name,
            "schema": schema_name,
            "rows": len(df),
            "columns": len(df.columns),
            "missing_columns": [],
            "type_mismatches": [],
            "null_counts": {},
            "valid": True
        }
        
        # Verificar colunas obrigatórias
        for col in required_columns:
            if col not in df.columns:
                validation_result["missing_columns"].append(col)
                validation_result["valid"] = False
        
        # Verificar tipos de colunas
        for col, expected_type in column_types.items():
            if col in df.columns:
                actual_type = str(df[col].dtype)
                
                # Converter publication_date para datetime se necessário
                # Convert datetime columns if they are objects
                if expected_type == "datetime64[ns]" and actual_type == "object":
                    try:
                        df[col] = pd.to_datetime(df[col], errors='coerce')
                        actual_type = "datetime64[ns]"
                        validation_result["type_fixed"] = True
                    except:
                        pass

                
                # Mapear tipos pandas para verificação flexível
                type_mapping = {
                    "object": ["object", "string"],
                    "float64": ["float64", "float32", "float", "Float64"],
                    "int64": ["int64", "int32", "int", "Int64"],
                    "datetime64[ns]": ["datetime64[ns]", "datetime64", "timestamp[ns]"]
                }
                
                type_match = False
                for expected_key, valid_types in type_mapping.items():
                    if expected_type == expected_key and actual_type in valid_types:
                        type_match = True
                        break
                
                # Se não encontrou match direto, verificar compatibilidade
                if not type_match:
                    if expected_type == "datetime64[ns]" and "datetime" in actual_type.lower():
                        type_match = True
                    elif expected_type == "float64" and ("float" in actual_type.lower() or "int" in actual_type.lower()):
                        type_match = True
                
                if not type_match:
                    validation_result["type_mismatches"].append({
                        "column": col,
                        "expected": expected_type,
                        "actual": actual_type
                    })
                    validation_result["valid"] = False
        
        # Contar valores nulos
        for col in df.columns:
            null_count = df[col].isna().sum()
            if null_count > 0:
                validation_result["null_counts"][col] = int(null_count)
        
        return validation_result
    
    def _validate_metrics(self, df: pd.DataFrame, file_path: Path) -> Dict:
        """Validate metrics DataFrame."""
        required_columns = [
            "metric_category", "metric_name", "metric_value", "unit", "generated_at"
        ]
        
        validation_result = {
            "file": file_path.name,
            "rows": len(df),
            "columns": len(df.columns),
            "missing_columns": [],
            "null_counts": {},
            "valid": True
        }
        
        # Verificar colunas obrigatórias
        for col in required_columns:
            if col not in df.columns:
                validation_result["missing_columns"].append(col)
                validation_result["valid"] = False
        
        # Verificar unicidade das métricas
        duplicate_metrics = df.duplicated(subset=['metric_category', 'metric_name']).sum()
        if duplicate_metrics > 0:
            validation_result["duplicate_metrics"] = int(duplicate_metrics)
            validation_result["valid"] = False
        
        # Contar valores nulos
        for col in df.columns:
            null_count = df[col].isna().sum()
            if null_count > 0 and col != 'generated_at':
                validation_result["null_counts"][col] = int(null_count)
        
        return validation_result
    
    def fix_silver_schema(self):
        """Corrigir o schema do Silver layer se necessário."""
        silver_path = project_root / "data/silver/tenders/all_sources.parquet"
        
        if not silver_path.exists():
            print("❌ Arquivo Silver não encontrado")
            return False
        
        try:
            df = pd.read_parquet(silver_path)
            print(f"📊 Arquivo Silver carregado: {len(df)} linhas, {len(df.columns)} colunas")
            
            # Verificar se temos as colunas que o Gold espera
            gold_required = ["contracting_authority", "contractor", "cpv_code"]
            silver_has = ["contracting_authorities", "contractors", "cpv_codes"]
            
            # Se o Silver tem as colunas originais (plurais) e não tem as do Gold (singulares)
            if all(col in df.columns for col in silver_has):
                print("✅ Silver layer tem schema original (colunas plurais)")
                
                # Criar colunas singulares para compatibilidade com Gold
                if 'contracting_authority' not in df.columns:
                    # Extrair primeira autoridade da lista
                    def extract_first_authority(auth_list):
                        if isinstance(auth_list, list) and len(auth_list) > 0:
                            if isinstance(auth_list[0], dict):
                                return auth_list[0].get('name', None)
                            return str(auth_list[0])
                        return None
                    
                    df['contracting_authority'] = df['contracting_authorities'].apply(extract_first_authority)
                    print("  ✓ Criada coluna contracting_authority")
                
                if 'contractor' not in df.columns:
                    # Extrair primeiro contratante da lista
                    def extract_first_contractor(contractor_list):
                        if isinstance(contractor_list, list) and len(contractor_list) > 0:
                            if isinstance(contractor_list[0], dict):
                                return contractor_list[0].get('name', None)
                            return str(contractor_list[0])
                        return None
                    
                    df['contractor'] = df['contractors'].apply(extract_first_contractor)
                    print("  ✓ Criada coluna contractor")
                
                if 'cpv_code' not in df.columns:
                    # Extrair primeiro CPV da lista
                    def extract_first_cpv(cpv_list):
                        if isinstance(cpv_list, list) and len(cpv_list) > 0:
                            if isinstance(cpv_list[0], dict):
                                return cpv_list[0].get('code', None)
                            return str(cpv_list[0])
                        return None
                    
                    df['cpv_code'] = df['cpv_codes'].apply(extract_first_cpv)
                    print("  ✓ Criada coluna cpv_code")
                
                # Converter publication_date para datetime se necessário
                if 'publication_date' in df.columns and df['publication_date'].dtype == 'object':
                    df['publication_date'] = pd.to_datetime(df['publication_date'], errors='coerce')
                    print("  ✓ Convertida publication_date para datetime")
                
                # Salvar arquivo corrigido
                df.to_parquet(silver_path, index=False)
                print(f"✅ Silver layer corrigido e salvo: {silver_path}")
                
                return True
            else:
                print("ℹ️  Schema já parece correto")
                return True
                
        except Exception as e:
            print(f"❌ Erro ao corrigir schema: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def generate_validation_report(self, fix_schema=False):
        """Generate comprehensive validation report."""
        print("=" * 60)
        print("DATA SCHEMA VALIDATION REPORT - CORRIGIDO")
        print("=" * 60)
        
        # Corrigir schema primeiro se solicitado
        if fix_schema:
            print("\n🔧 Corrigindo schema do Silver layer...")
            if not self.fix_silver_schema():
                print("❌ Falha ao corrigir schema")
                return False
        
        all_results = {}
        
        # Validar Silver layer
        print("\n🔍 Validando Silver layer...")
        silver_result = self.validate_silver_layer()
        all_results["silver"] = silver_result
        self._print_validation_result("Silver", silver_result)
        
        # Validar Gold layer
        print("\n🔍 Validando Gold layer...")
        gold_results = self.validate_gold_layer()
        all_results["gold"] = gold_results
        
        for component, result in gold_results.items():
            self._print_validation_result(f"Gold {component.capitalize()}", result)
        
        # Salvar relatório
        report_path = project_root / "logs/validation_report.json"
        report_path.parent.mkdir(exist_ok=True)
        
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(all_results, f, indent=2, default=str)
        
        print(f"\n📊 Relatório de validação salvo: {report_path}")
        
        # Resumo
        print("\n" + "=" * 60)
        print("RESUMO DA VALIDAÇÃO")
        print("=" * 60)
        
        all_valid = (
            silver_result.get("valid", False) and
            all(r.get("valid", False) for r in gold_results.values() if isinstance(r, dict))
        )
        
        if all_valid:
            print("✅ TODAS as camadas VALIDADAS com sucesso!")
        else:
            print("⚠️  Algumas validações FALHARAM. Verifique o relatório.")
        
        return all_valid
    
    def _print_validation_result(self, name: str, result: Dict):
        """Print validation result in readable format."""
        status = "✅" if result.get("valid", False) else "❌"
        print(f"   {status} {name}:")
        
        if "rows" in result:
            print(f"      • Rows: {result['rows']:,}")
            print(f"      • Columns: {result['columns']}")
        
        if result.get("missing_columns"):
            print(f"      • Missing columns: {', '.join(result['missing_columns'])}")
        
        if result.get("type_mismatches"):
            print(f"      • Type mismatches: {len(result['type_mismatches'])}")
            for mismatch in result['type_mismatches'][:2]:  # Mostrar apenas os primeiros
                print(f"         - {mismatch['column']}: esperado {mismatch['expected']}, encontrado {mismatch['actual']}")
            if len(result['type_mismatches']) > 2:
                print(f"         ... e mais {len(result['type_mismatches']) - 2} erros")
        
        if result.get("null_counts"):
            null_cols = [f"{col}({cnt})" for col, cnt in result['null_counts'].items() if cnt > 0]
            if null_cols:
                print(f"      • Null values: {', '.join(null_cols[:3])}")
                if len(null_cols) > 3:
                    print(f"        ... e mais {len(null_cols) - 3} colunas")

def main():
    """Main validation function."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Validar schemas de dados')
    parser.add_argument('--fix', action='store_true', help='Corrigir schema automaticamente')
    
    args = parser.parse_args()
    
    validator = SchemaValidator()
    validator.generate_validation_report(fix_schema=args.fix)

if __name__ == "__main__":
    main()