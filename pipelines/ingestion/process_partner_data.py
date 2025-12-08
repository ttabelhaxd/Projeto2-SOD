
"""Process and validate partner data files.

This script:
1. Validates partner Parquet files against schema
2. Converts to standardized format
3. Moves processed files to archive
4. Generates validation report

Usage:
    uv run python pipelines/ingestion/process_partner_data.py
"""

import sys
from pathlib import Path
import pandas as pd
import json
from datetime import datetime
import shutil

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from config.settings import ensure_directories


class PartnerDataProcessor:
    """Process and validate partner data files."""
    
    def __init__(self):
        self.project_root = project_root
        self.bronze_partner = project_root / "data/bronze/partner_data/tenders"
        self.archive_dir = self.bronze_partner / "archive"
        self.processed_dir = self.bronze_partner / "processed"
        
        ensure_directories()
        self.archive_dir.mkdir(exist_ok=True)
        self.processed_dir.mkdir(exist_ok=True)
        
        self.expected_schema = {
            'required': [
                'tender_id',
                'title', 
                'buyer',
                'publication_date',
                'deadline',
                'cpv_code',
                'estimated_value',
                'source'
            ],
            'optional': [
                'location',
                'tender_type',
                'contact_email',
                'documents_url',
                'description'
            ],
            'dtypes': {
                'tender_id': 'string',
                'title': 'string',
                'buyer': 'string',
                'publication_date': 'date',
                'deadline': 'date',
                'cpv_code': 'string',
                'estimated_value': 'float64',
                'source': 'string',
                'location': 'string',
                'tender_type': 'string',
                'contact_email': 'string',
                'documents_url': 'string',
                'description': 'string'
            }
        }
    
    def validate_partner_file(self, file_path: Path) -> dict:
        """Validate a partner Parquet file against schema."""
        validation_result = {
            'file': file_path.name,
            'timestamp': datetime.now().isoformat(),
            'is_valid': False,
            'issues': [],
            'statistics': {},
            'missing_required': [],
            'invalid_dtypes': []
        }
        
        try:
            df = pd.read_parquet(file_path)
            validation_result['statistics']['row_count'] = len(df)
            validation_result['statistics']['column_count'] = len(df.columns)
            validation_result['statistics']['columns'] = list(df.columns)
            
            missing_required = []
            for col in self.expected_schema['required']:
                if col not in df.columns:
                    missing_required.append(col)
            
            if missing_required:
                validation_result['missing_required'] = missing_required
                validation_result['issues'].append(f"Missing required columns: {missing_required}")
            
            invalid_dtypes = []
            for col, expected_type in self.expected_schema['dtypes'].items():
                if col in df.columns:
                    actual_type = str(df[col].dtype)
                    if expected_type == 'date':
                      
                        try:
                            pd.to_datetime(df[col], errors='raise')
                        except:
                            invalid_dtypes.append(f"{col}: expected date, got {actual_type}")
                    elif expected_type == 'float64':
                        if not pd.api.types.is_numeric_dtype(df[col]):
                            invalid_dtypes.append(f"{col}: expected numeric, got {actual_type}")
            
            if invalid_dtypes:
                validation_result['invalid_dtypes'] = invalid_dtypes
                validation_result['issues'].append(f"Invalid data types: {invalid_dtypes}")
            
          
            if 'tender_id' in df.columns:
                duplicate_count = df['tender_id'].duplicated().sum()
                if duplicate_count > 0:
                    validation_result['issues'].append(f"Found {duplicate_count} duplicate tender IDs")
                    validation_result['statistics']['duplicates'] = int(duplicate_count)
            
            for col in self.expected_schema['required']:
                if col in df.columns:
                    missing_count = df[col].isna().sum()
                    if missing_count > 0:
                        validation_result['issues'].append(
                            f"Column '{col}' has {missing_count} missing values"
                        )
                        validation_result['statistics'][f'{col}_missing'] = int(missing_count)
            
            date_columns = ['publication_date', 'deadline']
            for date_col in date_columns:
                if date_col in df.columns:
                    try:
                        pd.to_datetime(df[date_col], errors='raise')
                    except Exception as e:
                        validation_result['issues'].append(
                            f"Column '{date_col}' has invalid dates: {str(e)[:100]}"
                        )
            
            validation_result['is_valid'] = len(validation_result['issues']) == 0
            
            return validation_result
            
        except Exception as e:
            validation_result['issues'].append(f"Error reading file: {str(e)}")
            return validation_result
    
    def process_partner_file(self, file_path: Path) -> bool:
        """Process a valid partner file."""
        try:
            df = pd.read_parquet(file_path)
            
            date_columns = ['publication_date', 'deadline']
            for col in date_columns:
                if col in df.columns:
                    df[col] = pd.to_datetime(df[col], errors='coerce')
            
            if 'estimated_value' in df.columns:
                df['estimated_value'] = pd.to_numeric(df['estimated_value'], errors='coerce')
            
            df['_processed_at'] = datetime.now()
            df['_original_filename'] = file_path.name
            df['_processing_batch'] = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            processed_file = self.processed_dir / f"processed_{file_path.stem}_{timestamp}.parquet"
            df.to_parquet(processed_file, index=False)
            
            archive_file = self.archive_dir / f"{file_path.stem}_{timestamp}{file_path.suffix}"
            shutil.copy2(file_path, archive_file)
            
            print(f"  ✓ Processed: {file_path.name} → {processed_file.name}")
            print(f"    Archived: {archive_file.name}")
            
            return True
            
        except Exception as e:
            print(f"  ✗ Error processing {file_path.name}: {e}")
            return False
    
    def process_all_partner_files(self):
        """Process all partner files in the directory."""
        print("=" * 80)
        print("PARTNER DATA PROCESSING")
        print("=" * 80)
        
        all_files = list(self.bronze_partner.rglob("*.parquet"))
        partner_files = [
            f for f in all_files 
            if 'example' not in f.name.lower() 
            and 'processed' not in f.name.lower()
            and 'archive' not in str(f)
        ]
        
        if not partner_files:
            print("No partner files to process (excluding examples)")
            print(f"Example file: {self.bronze_partner / 'example_partner_data.parquet'}")
            return
        
        print(f"Found {len(partner_files)} partner files to process")
        
        validation_results = []
        processed_count = 0
        failed_count = 0
        
        for file_path in partner_files:
            print(f"\n📋 Processing: {file_path.name}")
            
            validation = self.validate_partner_file(file_path)
            validation_results.append(validation)
            
            if validation['is_valid']:
                print(f"  ✅ Validation passed")
                if self.process_partner_file(file_path):
                    processed_count += 1
                else:
                    failed_count += 1
            else:
                print(f"  ❌ Validation failed:")
                for issue in validation['issues'][:3]:  
                    print(f"    - {issue}")
                if len(validation['issues']) > 3:
                    print(f"    ... and {len(validation['issues']) - 3} more issues")
                failed_count += 1
        
        self.generate_processing_report(validation_results, processed_count, failed_count)
        
        print("\n" + "=" * 80)
        print("PROCESSING COMPLETE")
        print("=" * 80)
        print(f"Processed: {processed_count}")
        print(f"Failed: {failed_count}")
        print(f"Total: {len(partner_files)}")
        
        if processed_count > 0:
            print(f"\n✅ Processed files saved to: {self.processed_dir}")
            print(f"📁 Original files archived to: {self.archive_dir}")
            print(f"\n💡 Next: Run bronze_to_silver.py to integrate into main pipeline")
    
    def generate_processing_report(self, validations, processed_count, failed_count):
        """Generate comprehensive processing report."""
        report = {
            'processing_date': datetime.now().isoformat(),
            'summary': {
                'total_files': len(validations),
                'processed': processed_count,
                'failed': failed_count,
                'success_rate': processed_count / len(validations) if validations else 0
            },
            'validations': validations,
            'schema': self.expected_schema
        }
        
        report_file = self.bronze_partner / "processing_report.json"
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        summary_data = []
        for val in validations:
            summary_data.append({
                'file': val['file'],
                'is_valid': val['is_valid'],
                'row_count': val['statistics'].get('row_count', 0),
                'column_count': val['statistics'].get('column_count', 0),
                'issue_count': len(val['issues']),
                'missing_required': ', '.join(val.get('missing_required', [])),
                'main_issue': val['issues'][0] if val['issues'] else 'None'
            })
        
        if summary_data:
            df = pd.DataFrame(summary_data)
            csv_file = self.bronze_partner / "processing_summary.csv"
            df.to_csv(csv_file, index=False, encoding='utf-8')
            
            print(f"\n📊 Summary report: {report_file}")
            print(f"📈 CSV summary: {csv_file}")


def main():
    """Main processing function."""
    processor = PartnerDataProcessor()
    processor.process_all_partner_files()


if __name__ == "__main__":
    main()
