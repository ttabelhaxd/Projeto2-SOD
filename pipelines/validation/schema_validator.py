"""Schema validation for data quality checks."""

import pandas as pd
import json
from pathlib import Path
import sys
from typing import Dict, List, Any

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

class SchemaValidator:
    """Validate data schemas across layers."""
    
    def __init__(self):
        self.expected_schemas = self._load_expected_schemas()
        
    def _load_expected_schemas(self) -> Dict:
        """Load expected schemas for each layer."""
        return {
            "silver": {
                "required_columns": [
                    "source", "source_id", "contract_object", "procedure_type",
                    "contracting_authority", "contractor", "cpv_code", "contract_price",
                    "publication_date", "state"
                ],
                "column_types": {
                    "source": "object",
                    "source_id": "object", 
                    "contract_object": "object",
                    "procedure_type": "object",
                    "contracting_authority": "object",
                    "contractor": "object",
                    "cpv_code": "object",
                    "contract_price": "float64",
                    "publication_date": "datetime64[ns]",
                    "state": "object"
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
                    "contracting_authority": "object",
                    "contractor": "object",
                    "cpv_code": "object",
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
        """Validate a DataFrame against expected schema."""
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
                
                # Mapear tipos pandas para nomes mais simples
                type_mapping = {
                    "object": ["object", "string"],
                    "float64": ["float64", "float32", "float"],
                    "int64": ["int64", "int32", "int"],
                    "datetime64[ns]": ["datetime64[ns]", "datetime64"]
                }
                
                type_match = False
                for expected_key, valid_types in type_mapping.items():
                    if expected_type == expected_key and actual_type in valid_types:
                        type_match = True
                        break
                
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
        if duplicate_metric > 0:
            validation_result["duplicate_metrics"] = int(duplicate_metrics)
            validation_result["valid"] = False
        
        # Contar valores nulos
        for col in df.columns:
            null_count = df[col].isna().sum()
            if null_count > 0 and col != 'generated_at':
                validation_result["null_counts"][col] = int(null_count)
        
        return validation_result
    
    def generate_validation_report(self):
        """Generate comprehensive validation report."""
        print("=" * 60)
        print("DATA SCHEMA VALIDATION REPORT")
        print("=" * 60)
        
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
        
        if result.get("null_counts"):
            null_cols = [f"{col}({cnt})" for col, cnt in result['null_counts'].items() if cnt > 0]
            if null_cols:
                print(f"      • Null values: {', '.join(null_cols[:3])}")
                if len(null_cols) > 3:
                    print(f"        ... e mais {len(null_cols) - 3} colunas")

def main():
    """Main validation function."""
    validator = SchemaValidator()
    validator.generate_validation_report()

if __name__ == "__main__":
    main()