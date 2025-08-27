#!/usr/bin/env python3
"""
VIINA Full Dataset Extractor with Time-Based Chunking

This script extracts ALL VIINA incident data from 2023-2025 and automatically
splits the output into manageable chunks organized by time period (month or quarter).
Files are kept under 50MB for easy handling.

Requirements:
    pip install pandas geopandas requests tqdm
"""

import io
import json
import zipfile
from pathlib import Path
import pandas as pd
import geopandas as gpd
import requests
from tqdm import tqdm
import argparse
import logging
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime
import os
import time
import re

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Try to import translation library
try:
    from deep_translator import GoogleTranslator
    HAS_TRANSLATOR = True
except ImportError:
    HAS_TRANSLATOR = False
    logger.warning("Translation not available. Install with: pip install deep-translator")

class VIINAFullExtractor:
    """Extract and chunk VIINA incident data with precise timestamps."""
    
    BASE_URL = "https://raw.githubusercontent.com/zhukovyuri/VIINA/main/Data"
    MAX_FILE_SIZE_MB = 50  # Maximum size per output file in MB
    
    def __init__(self, data_dir: str = "viina_data", output_dir: str = "output"):
        self.data_dir = Path(data_dir)
        self.output_dir = Path(output_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.output_dir.mkdir(exist_ok=True)
        
        # Create organized output subdirectories
        self.monthly_dir = self.output_dir / "monthly"
        self.quarterly_dir = self.output_dir / "quarterly"
        self.monthly_dir.mkdir(exist_ok=True)
        self.quarterly_dir.mkdir(exist_ok=True)
        
        # VIINA tactic flags for event classification
        self.tactic_flags = [
            "t_airstrike_b", "t_uav_b", "t_artillery_b", "t_aad_b", "t_firefight_b", 
            "t_armor_b", "t_ied_b", "t_raid_b", "t_property_b", "t_hospital_b", 
            "t_cyber_b", "t_airalert_b", "t_control_b", "t_arrest_b", "t_occupy_b",
            "t_milcas_b", "t_civcas_b", "t_retreat_b", "t_loc_b", "t_san_b"
        ]
    
    def download_file(self, url: str, local_path: Path, force: bool = False) -> bool:
        """Download a file from URL to local path."""
        if local_path.exists() and not force:
            logger.info(f"Using cached file: {local_path}")
            return True
            
        try:
            logger.info(f"Downloading {url}")
            response = requests.get(url, stream=True)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            
            with open(local_path, 'wb') as f:
                with tqdm(total=total_size, unit='iB', unit_scale=True, desc=local_path.name) as pbar:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            pbar.update(len(chunk))
            
            logger.info(f"Downloaded: {local_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to download {url}: {e}")
            return False
    
    def download_all_data(self, years: List[int], force: bool = False) -> Dict[str, Path]:
        """Download all VIINA data for specified years."""
        files = {}
        
        logger.info(f"Downloading VIINA data for years: {years}")
        
        # Download raw event data for each year
        for year in years:
            # Event info files (timestamps, coordinates, text)
            info_filename = f"event_info_latest_{year}.zip"
            info_url = f"https://media.githubusercontent.com/media/zhukovyuri/VIINA/main/Data/{info_filename}"
            info_path = self.data_dir / f"event_info_{year}.zip"
            
            if self.download_file(info_url, info_path, force):
                files[f'info_{year}'] = info_path
            
            # Event labels files (tactic flags)
            labels_filename = f"event_labels_latest_{year}.zip"
            labels_url = f"https://media.githubusercontent.com/media/zhukovyuri/VIINA/main/Data/{labels_filename}"
            labels_path = self.data_dir / f"event_labels_{year}.zip"
            
            if self.download_file(labels_url, labels_path, force):
                files[f'labels_{year}'] = labels_path
        
        # Download tessellation data for place names
        tess_url = f"{self.BASE_URL}/gn_UA_tess.geojson"
        tess_path = self.data_dir / "gn_UA_tess.geojson"
        
        if self.download_file(tess_url, tess_path, force):
            files['tessellation'] = tess_path
            
        return files
    
    def read_csv_from_zip(self, zip_path: Path) -> Optional[pd.DataFrame]:
        """Extract and read CSV from ZIP archive."""
        try:
            with zipfile.ZipFile(zip_path, 'r') as z:
                csv_files = [n for n in z.namelist() if n.lower().endswith('.csv')]
                if not csv_files:
                    return None
                
                csv_name = csv_files[0]
                with z.open(csv_name) as f:
                    return pd.read_csv(f, low_memory=False)
                    
        except Exception as e:
            logger.error(f"Failed to read CSV from {zip_path}: {e}")
            return None
    
    def normalize_datetime(self, df: pd.DataFrame) -> pd.DataFrame:
        """Convert date and time columns to SQLite datetime format."""
        # Find date and time columns (may have _x/_y suffixes after join)
        date_col = None
        time_col = None
        
        for col in df.columns:
            if col in ['date', 'date_x', 'date_y']:
                date_col = col
                break
        
        for col in df.columns:
            if col in ['time', 'time_x', 'time_y']:
                time_col = col
                break
        
        if date_col and time_col:
            def parse_datetime(date_val, time_val):
                try:
                    if pd.isna(date_val):
                        return None
                    
                    date_str = str(int(float(date_val)))
                    if len(date_str) != 8:
                        return None
                    
                    year = date_str[:4]
                    month = date_str[4:6]
                    day = date_str[6:8]
                    
                    if pd.isna(time_val) or str(time_val) == 'nan':
                        time_val = '00:00'
                    
                    time_str = str(time_val).strip()
                    if ':' in time_str:
                        time_parts = time_str.split(':')
                        hour = time_parts[0].zfill(2)
                        minute = time_parts[1].zfill(2) if len(time_parts) > 1 else '00'
                    else:
                        hour = '00'
                        minute = '00'
                    
                    return f"{year}-{month}-{day} {hour}:{minute}:00"
                    
                except Exception:
                    return None
            
            df["datetime"] = df.apply(lambda row: parse_datetime(row[date_col], row[time_col]), axis=1)
            
        elif date_col:
            def parse_date_only(date_val):
                try:
                    if pd.isna(date_val):
                        return None
                    date_str = str(int(float(date_val)))
                    if len(date_str) != 8:
                        return None
                    year = date_str[:4]
                    month = date_str[4:6]
                    day = date_str[6:8]
                    return f"{year}-{month}-{day} 00:00:00"
                except Exception:
                    return None
            
            df["datetime"] = df[date_col].apply(parse_date_only)
        
        return df
    
    def normalize_coordinates(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize longitude and latitude columns."""
        if 'longitude' in df.columns:
            df["lon"] = pd.to_numeric(df['longitude'], errors="coerce")
        elif 'lon' in df.columns:
            df["lon"] = pd.to_numeric(df['lon'], errors="coerce")
            
        if 'latitude' in df.columns:
            df["lat"] = pd.to_numeric(df['latitude'], errors="coerce")
        elif 'lat' in df.columns:
            df["lat"] = pd.to_numeric(df['lat'], errors="coerce")
            
        return df
    
    def derive_event_type(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create human-readable event types from tactic flags."""
        existing_flags = [c for c in self.tactic_flags if c in df.columns]
        
        def collapse_event_type(row):
            tags = []
            for flag in existing_flags:
                value = row.get(flag, 0)
                if value == 1 or str(value).lower() == "true":
                    clean_tag = flag.replace("t_", "").replace("_b", "")
                    tags.append(clean_tag)
            return "|".join(tags) if tags else None
        
        df["event_type"] = df.apply(collapse_event_type, axis=1)
        return df
    
    def add_text_info(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add headline text column."""
        if 'text' in df.columns:
            df["headline"] = df['text']
        elif 'source' in df.columns:
            df["headline"] = df['source']
        return df
    
    def translate_headlines(self, df: pd.DataFrame, translate: bool = False, sample_only: int = None) -> pd.DataFrame:
        """Translate headlines to English, replacing original text."""
        if not translate or 'headline' not in df.columns:
            return df
        
        if not HAS_TRANSLATOR:
            logger.warning("Translation requested but deep-translator not installed")
            return df
        
        logger.info(f"Translating {len(df) if not sample_only else min(sample_only, len(df))} headlines to English...")
        
        translator = GoogleTranslator(source='auto', target='en')
        translation_cache = {}
        
        # Determine how many to translate
        rows_to_translate = len(df) if not sample_only else min(sample_only, len(df))
        
        for idx in tqdm(range(rows_to_translate), desc="Translating", disable=rows_to_translate < 100):
            if pd.isna(df.iloc[idx]['headline']) or not df.iloc[idx]['headline']:
                continue
            
            original = df.iloc[idx]['headline']
            
            # Check cache
            cache_key = original[:100] if len(original) > 100 else original
            if cache_key in translation_cache:
                df.at[df.index[idx], 'headline'] = translation_cache[cache_key]
                continue
            
            try:
                # Rate limiting
                time.sleep(0.1)
                
                # Translate
                translated = translator.translate(original)
                
                # Replace original with translation
                df.at[df.index[idx], 'headline'] = translated
                translation_cache[cache_key] = translated
                
            except Exception as e:
                # Keep original if translation fails
                logger.debug(f"Translation failed for row {idx}: {e}")
                continue
        
        logger.info("Translation complete")
        return df
    
    def load_place_mapping(self, tess_path: Path) -> pd.DataFrame:
        """Load geonameid to place name mapping."""
        try:
            logger.info(f"Loading place name mappings")
            gdf = gpd.read_file(tess_path)
            
            name_candidates = [c for c in gdf.columns if c.lower() in ("name", "asciiname", "name_en")]
            name_col = name_candidates[0] if name_candidates else None
            
            keep_cols = ["geonameid"]
            if name_col:
                keep_cols.append(name_col)
                
            for candidate in ("adm1name", "adm2name", "population"):
                if candidate in gdf.columns:
                    keep_cols.append(candidate)
            
            places = gdf[keep_cols].copy()
            if name_col:
                places = places.rename(columns={name_col: "place_name"})
                
            logger.info(f"Loaded {len(places)} place mappings")
            return places
            
        except Exception as e:
            logger.error(f"Failed to load place mappings: {e}")
            return pd.DataFrame()
    
    def process_year_data(self, info_path: Path, labels_path: Path) -> pd.DataFrame:
        """Process data for a single year."""
        # Load info and labels
        info_df = self.read_csv_from_zip(info_path)
        if info_df is None:
            return pd.DataFrame()
        
        labels_df = self.read_csv_from_zip(labels_path)
        if labels_df is None:
            return pd.DataFrame()
        
        logger.info(f"Processing {len(info_df)} incidents from {info_path.name}")
        
        # Join on event_id
        if 'event_id' in info_df.columns and 'event_id' in labels_df.columns:
            events = info_df.merge(labels_df, on='event_id', how='inner')
        else:
            logger.warning(f"Cannot join data - missing event_id")
            return pd.DataFrame()
        
        # Process columns
        events = self.normalize_datetime(events)
        events = self.normalize_coordinates(events)
        events = self.derive_event_type(events)
        events = self.add_text_info(events)
        
        return events
    
    def sanitize_text_field(self, text):
        """Sanitize text fields for CSV output."""
        if pd.isna(text):
            return ""
        
        # Convert to string if not already
        text = str(text)
        
        # Remove or replace problematic characters
        # Remove null bytes
        text = text.replace('\x00', '')
        
        # Normalize quotes - replace smart quotes with regular quotes
        text = text.replace('"', '"').replace('"', '"')  # Smart double quotes
        text = text.replace(''', "'").replace(''', "'")  # Smart single quotes
        text = text.replace('„', '"').replace('"', '"')  # German/Eastern European quotes
        text = text.replace('«', '"').replace('»', '"')  # French/Russian quotes
        
        # Replace multiple consecutive quotes with single quotes
        text = re.sub(r'"{2,}', '"', text)
        text = re.sub(r"'{2,}", "'", text)
        
        # Remove or replace control characters except newlines and tabs
        text = re.sub(r'[\x01-\x08\x0B-\x1F\x7F]', ' ', text)
        
        # Replace newlines and tabs with spaces for CSV compatibility
        text = text.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')
        
        # Collapse multiple spaces
        text = re.sub(r'\s+', ' ', text)
        
        return text.strip()
    
    def clean_dataset(self, df: pd.DataFrame, places: pd.DataFrame) -> pd.DataFrame:
        """Clean and finalize dataset with only 6 essential columns."""
        # Join place names
        if not places.empty:
            geonameid_col = None
            for col in ['geonameid', 'geonameid_x', 'geonameid_y']:
                if col in df.columns:
                    geonameid_col = col
                    break
            
            if geonameid_col:
                df = df.merge(places, left_on=geonameid_col, right_on='geonameid', how="left")
                if geonameid_col != 'geonameid':
                    df['geonameid'] = df[geonameid_col]
        
        # Build clean dataset with only 6 essential columns
        clean_cols = ["datetime", "lon", "lat", "place_name", "event_type", "headline"]
        
        # Ensure all columns exist
        for col in clean_cols:
            if col not in df.columns:
                if col == "place_name" and "asciiname" in df.columns:
                    df["place_name"] = df["asciiname"]
                elif col == "place_name":
                    df["place_name"] = "Unknown"
                elif col == "headline" and "source" in df.columns:
                    df["headline"] = df["source"]
                else:
                    df[col] = ""
        
        # Create clean dataset
        clean = df[clean_cols].copy()
        
        # Remove rows missing essential data
        essential = ["datetime", "lon", "lat"]
        for col in essential:
            clean = clean[clean[col].notna()]
        
        # Sort by datetime
        clean = clean.sort_values("datetime")
        
        # Sanitize text fields to prevent CSV corruption
        text_columns = ['headline', 'place_name']
        
        for col in text_columns:
            logger.debug(f"Sanitizing text column: {col}")
            clean[col] = clean[col].apply(self.sanitize_text_field)
        
        return clean
    
    def estimate_file_size(self, df: pd.DataFrame) -> float:
        """Estimate CSV file size in MB."""
        # Write sample to estimate size
        sample_size = min(100, len(df))
        sample = df.head(sample_size)
        csv_str = sample.to_csv(index=False)
        bytes_per_row = len(csv_str.encode('utf-8')) / sample_size
        estimated_bytes = bytes_per_row * len(df)
        return estimated_bytes / (1024 * 1024)  # Convert to MB
    
    def split_by_time_period(self, df: pd.DataFrame) -> List[Tuple[str, pd.DataFrame]]:
        """Split dataframe by time period to keep files under size limit."""
        if df.empty or 'datetime' not in df.columns:
            return [("all", df)]
        
        # Parse datetime strings to actual datetime objects for grouping
        df['dt_parsed'] = pd.to_datetime(df['datetime'], errors='coerce')
        df = df[df['dt_parsed'].notna()]
        
        # Check total size
        total_size = self.estimate_file_size(df)
        logger.info(f"Total estimated size: {total_size:.1f} MB for {len(df)} incidents")
        
        chunks = []
        
        if total_size <= self.MAX_FILE_SIZE_MB:
            # Single file is fine
            period = f"{df['dt_parsed'].min().strftime('%Y%m')}-{df['dt_parsed'].max().strftime('%Y%m')}"
            chunks.append((period, df.drop('dt_parsed', axis=1)))
        else:
            # Try monthly chunks first
            df['year_month'] = df['dt_parsed'].dt.to_period('M')
            monthly_groups = df.groupby('year_month')
            
            monthly_ok = True
            monthly_chunks = []
            
            for period, group in monthly_groups:
                size = self.estimate_file_size(group)
                if size > self.MAX_FILE_SIZE_MB:
                    monthly_ok = False
                    break
                monthly_chunks.append((str(period).replace('-', ''), group))
            
            if monthly_ok:
                logger.info(f"Using monthly chunks ({len(monthly_chunks)} files)")
                for period, group in monthly_chunks:
                    chunks.append((period, group.drop(['dt_parsed', 'year_month'], axis=1)))
            else:
                # Use quarterly chunks
                df['year_quarter'] = df['dt_parsed'].dt.to_period('Q')
                quarterly_groups = df.groupby('year_quarter')
                
                logger.info(f"Using quarterly chunks")
                for period, group in quarterly_groups:
                    size = self.estimate_file_size(group)
                    if size > self.MAX_FILE_SIZE_MB:
                        # Even quarters too big, split further
                        # Split quarter into months
                        group['year_month'] = group['dt_parsed'].dt.to_period('M')
                        for month_period, month_group in group.groupby('year_month'):
                            chunk_name = str(month_period).replace('-', '')
                            chunks.append((chunk_name, month_group.drop(['dt_parsed', 'year_quarter', 'year_month'], axis=1)))
                    else:
                        chunk_name = str(period).replace('-', 'Q')
                        chunks.append((chunk_name, group.drop(['dt_parsed', 'year_quarter'], axis=1)))
        
        return chunks
    
    def save_chunked_data(self, chunks: List[Tuple[str, pd.DataFrame]], base_name: str = "viina_incidents"):
        """Save data chunks to organized directories."""
        saved_files = []
        
        for period, df in chunks:
            if df.empty:
                continue
            
            # Determine if this is monthly or quarterly data
            if 'Q' in period:
                output_dir = self.quarterly_dir
                filename = f"{base_name}_{period}.csv"
            else:
                output_dir = self.monthly_dir
                filename = f"{base_name}_{period}.csv"
            
            output_path = output_dir / filename
            
            # Save the file with proper CSV handling for quotes and special characters
            df.to_csv(output_path, 
                     index=False,
                     quoting=1,  # csv.QUOTE_ALL - quote all fields
                     escapechar='\\',  # Use backslash for escaping
                     encoding='utf-8-sig',  # UTF-8 with BOM for Excel compatibility
                     lineterminator='\n')  # Consistent line endings
            file_size = output_path.stat().st_size / (1024 * 1024)  # MB
            
            logger.info(f"Saved {len(df):,} incidents to {output_path} ({file_size:.1f} MB)")
            saved_files.append(output_path)
        
        return saved_files
    
    def run_full_extraction(self, years: List[int] = None, force_download: bool = False, 
                           translate: bool = False, translation_sample: int = None):
        """Run complete extraction with automatic chunking and optional translation."""
        if years is None:
            years = [2023, 2024, 2025]
        
        logger.info("="*60)
        logger.info(f"Starting VIINA Full Extraction for {years}")
        logger.info("="*60)
        
        # Download all data
        files = self.download_all_data(years, force=force_download)
        
        if 'tessellation' not in files:
            logger.error("Failed to download tessellation data")
            return
        
        # Load place mappings once
        places = self.load_place_mapping(files['tessellation'])
        
        # Process each year and accumulate data
        all_data = []
        
        for year in sorted(years):
            info_key = f'info_{year}'
            labels_key = f'labels_{year}'
            
            if info_key not in files or labels_key not in files:
                logger.warning(f"Missing data files for {year}")
                continue
            
            # Process year data
            year_data = self.process_year_data(files[info_key], files[labels_key])
            
            if not year_data.empty:
                # Clean and add place names
                year_data = self.clean_dataset(year_data, places)
                
                # Translate if requested
                if translate:
                    year_data = self.translate_headlines(year_data, translate=True, sample_only=translation_sample)
                
                all_data.append(year_data)
                logger.info(f"Processed {len(year_data):,} incidents for {year}")
        
        if not all_data:
            logger.error("No data processed")
            return
        
        # Combine all data
        logger.info("Combining all years...")
        combined = pd.concat(all_data, ignore_index=True)
        logger.info(f"Total incidents: {len(combined):,}")
        
        # Split into chunks
        logger.info("Splitting data into time-based chunks...")
        chunks = self.split_by_time_period(combined)
        
        # Save chunks
        logger.info(f"Saving {len(chunks)} data files...")
        saved_files = self.save_chunked_data(chunks)
        
        # Print summary
        self.print_summary(combined, saved_files)
        
        return combined
    
    def print_summary(self, df: pd.DataFrame, saved_files: List[Path]):
        """Print extraction summary."""
        print("\n" + "="*60)
        print("VIINA FULL EXTRACTION COMPLETE")
        print("="*60)
        
        if not df.empty and 'datetime' in df.columns:
            print(f"Total incidents extracted: {len(df):,}")
            
            # Parse datetime strings for analysis
            dt_series = pd.to_datetime(df['datetime'], errors='coerce')
            valid_dates = dt_series[dt_series.notna()]
            
            if not valid_dates.empty:
                print(f"Date range: {valid_dates.min().strftime('%Y-%m-%d')} to {valid_dates.max().strftime('%Y-%m-%d')}")
        
        print(f"\nFiles created: {len(saved_files)}")
        print("\nOutput structure:")
        
        # Group files by directory
        monthly_files = [f for f in saved_files if 'monthly' in str(f)]
        quarterly_files = [f for f in saved_files if 'quarterly' in str(f)]
        
        if monthly_files:
            print(f"  📁 monthly/ ({len(monthly_files)} files)")
            for f in monthly_files[:3]:
                size_mb = f.stat().st_size / (1024 * 1024)
                print(f"     - {f.name} ({size_mb:.1f} MB)")
            if len(monthly_files) > 3:
                print(f"     ... and {len(monthly_files)-3} more")
        
        if quarterly_files:
            print(f"  📁 quarterly/ ({len(quarterly_files)} files)")
            for f in quarterly_files[:3]:
                size_mb = f.stat().st_size / (1024 * 1024)
                print(f"     - {f.name} ({size_mb:.1f} MB)")
            if len(quarterly_files) > 3:
                print(f"     ... and {len(quarterly_files)-3} more")
        
        # Total size
        total_size = sum(f.stat().st_size for f in saved_files) / (1024 * 1024)
        print(f"\nTotal data size: {total_size:.1f} MB")
        
        # Event type summary
        if 'event_type' in df.columns:
            print(f"\nTop event types:")
            event_counts = df['event_type'].value_counts().head(5)
            for event_type, count in event_counts.items():
                print(f"  {event_type}: {count:,}")
        
        print("="*60)
        print(f"✅ Data saved to: {self.output_dir}")
        print("="*60)


def main():
    parser = argparse.ArgumentParser(
        description="Extract complete VIINA Ukraine dataset with automatic chunking"
    )
    parser.add_argument(
        "--years", 
        nargs="+", 
        type=int, 
        default=[2023, 2024, 2025], 
        help="Years to extract (default: 2023 2024 2025)"
    )
    parser.add_argument(
        "--data-dir", 
        default="viina_data", 
        help="Directory for cached downloads (default: viina_data)"
    )
    parser.add_argument(
        "--output-dir", 
        default="output", 
        help="Directory for output files (default: output)"
    )
    parser.add_argument(
        "--force-download", 
        action="store_true", 
        help="Force re-download even if files exist"
    )
    parser.add_argument(
        "--max-size", 
        type=int, 
        default=50, 
        help="Maximum file size in MB (default: 50)"
    )
    parser.add_argument(
        "--verbose", "-v", 
        action="store_true", 
        help="Enable verbose logging"
    )
    parser.add_argument(
        "--translate",
        action="store_true",
        default=True,
        help="Translate headlines to English (replaces original text, enabled by default)"
    )
    parser.add_argument(
        "--no-translate",
        action="store_true",
        help="Disable translation (keep original text)"
    )
    parser.add_argument(
        "--translation-sample",
        type=int,
        help="Only translate first N records per year (for testing)"
    )
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Handle translation flags
    translate_enabled = args.translate and not args.no_translate
    
    # Create extractor
    extractor = VIINAFullExtractor(data_dir=args.data_dir, output_dir=args.output_dir)
    
    if args.max_size:
        extractor.MAX_FILE_SIZE_MB = args.max_size
    
    # Run extraction
    print(f"🚀 Starting VIINA full extraction for years: {args.years}")
    print(f"📁 Output will be organized in: {extractor.output_dir}")
    print(f"📊 Maximum file size: {extractor.MAX_FILE_SIZE_MB} MB")
    print(f"🌐 Translation enabled: {translate_enabled}")
    
    dataset = extractor.run_full_extraction(
        years=args.years, 
        force_download=args.force_download,
        translate=translate_enabled,
        translation_sample=args.translation_sample
    )
    
    if dataset is not None and not dataset.empty:
        print(f"\n✅ Extraction complete!")
    else:
        print(f"\n❌ Extraction failed")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())