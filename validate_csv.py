#!/usr/bin/env python3
"""
CSV Validator for VIINA Dataset Files

Validates that CSV files are properly formatted and can be read without errors.
"""
import pandas as pd
import csv
import sys
from pathlib import Path
import argparse

def validate_csv_file(filepath: Path) -> tuple:
    """
    Validate a single CSV file.
    Returns (is_valid, row_count, column_count, error_message)
    """
    try:
        # First try with pandas (most common usage)
        df = pd.read_csv(filepath, nrows=5)
        column_count = len(df.columns)
        
        # Now count total rows efficiently
        with open(filepath, 'r', encoding='utf-8-sig') as f:
            row_count = sum(1 for _ in f) - 1  # Subtract header
        
        # Check for common issues
        issues = []
        
        # Check for unnamed columns (usually indicates parsing errors)
        unnamed_cols = [col for col in df.columns if 'Unnamed' in str(col)]
        if unnamed_cols:
            issues.append(f"Found {len(unnamed_cols)} unnamed columns")
        
        # Try to read the entire file with csv module for strict validation
        with open(filepath, 'r', encoding='utf-8-sig') as f:
            reader = csv.reader(f)
            header = next(reader)
            
            # Check a sample of rows
            for i, row in enumerate(reader):
                if i >= 100:  # Check first 100 rows
                    break
                if len(row) != len(header):
                    issues.append(f"Row {i+2} has {len(row)} columns, expected {len(header)}")
        
        if issues:
            return False, row_count, column_count, "; ".join(issues)
        
        return True, row_count, column_count, None
        
    except pd.errors.ParserError as e:
        return False, 0, 0, f"Pandas parsing error: {str(e)}"
    except csv.Error as e:
        return False, 0, 0, f"CSV parsing error: {str(e)}"
    except Exception as e:
        return False, 0, 0, f"Unexpected error: {str(e)}"

def validate_directory(directory: Path):
    """Validate all CSV files in a directory."""
    csv_files = list(directory.glob("*.csv"))
    
    if not csv_files:
        print(f"No CSV files found in {directory}")
        return
    
    print(f"Validating {len(csv_files)} CSV files in {directory}")
    print("="*60)
    
    total_valid = 0
    total_rows = 0
    issues_found = []
    
    for csv_file in sorted(csv_files):
        is_valid, rows, cols, error = validate_csv_file(csv_file)
        
        status = "✅ VALID" if is_valid else "❌ INVALID"
        print(f"{status} {csv_file.name:40} {rows:8,} rows x {cols:3} cols")
        
        if is_valid:
            total_valid += 1
            total_rows += rows
        else:
            issues_found.append((csv_file.name, error))
    
    print("="*60)
    print(f"Summary: {total_valid}/{len(csv_files)} files valid")
    print(f"Total rows: {total_rows:,}")
    
    if issues_found:
        print("\n⚠️  Issues found:")
        for filename, error in issues_found:
            print(f"  {filename}: {error}")
    else:
        print("\n✅ All files valid!")

def main():
    parser = argparse.ArgumentParser(description="Validate VIINA CSV files")
    parser.add_argument(
        "path",
        help="Path to CSV file or directory containing CSV files"
    )
    
    args = parser.parse_args()
    
    path = Path(args.path)
    
    if path.is_file():
        # Validate single file
        is_valid, rows, cols, error = validate_csv_file(path)
        if is_valid:
            print(f"✅ {path.name} is valid ({rows:,} rows x {cols} columns)")
        else:
            print(f"❌ {path.name} is invalid: {error}")
            sys.exit(1)
    elif path.is_dir():
        # Validate directory
        validate_directory(path)
    else:
        print(f"Error: {path} is not a valid file or directory")
        sys.exit(1)

if __name__ == "__main__":
    main()