# VIINA Ukraine Violence Data - Complete Documentation

## Overview

This project provides tools to extract, process, and analyze violence incident data from the VIINA (Violent Incident Information from News Articles) project, focusing on Ukraine conflict data from 2023-2025. The tools create clean, analysis-ready datasets with precise timestamps, geographic coordinates, and event classifications.

## About VIINA

**VIINA (Violent Incident Information from News Articles)** is a machine learning-based system that extracts structured data on violent incidents from news articles in Ukrainian and Russian media. The project is maintained by researchers studying conflict dynamics and provides near real-time incident data with geographic precision.

### VIINA Project Details
- **GitHub Repository**: https://github.com/zhukovyuri/VIINA
- **Principal Investigator**: Yuri Zhukov (University of Michigan)
- **License**: Open Database License (ODbL) - Attribution required
- **Data Sources**: Ukrainian and Russian news media, official military reports
- **Geographic Coverage**: Ukraine and surrounding regions
- **Temporal Coverage**: 2022-present (this project focuses on 2023-2025)

## Current Dataset

### What We Have
- **271,613 violence incidents** from January 2023 to August 2025
- **32 monthly CSV files** organized in `output/monthly/`
- **Clean 6-column format** for easy analysis and database import
- **Total size**: 82.4 MB (efficient for analysis tools)
- **Geographic coverage**: All Ukrainian regions with precise coordinates

## How to Run the Extractor

### Prerequisites
```bash
# Install Python dependencies
pip install -r requirements.txt

# Optional: Install translation dependencies (if you want English translations)
pip install -r requirements_translation.txt
```

### Basic Usage
```bash
# Extract all data (2023-2025) without translation (fast)
python viina_full_extractor.py --no-translate

# Extract with English translation (very slow - 40+ hours)
python viina_full_extractor.py --translate

# Extract specific years only
python viina_full_extractor.py --years 2024 2025 --no-translate

# Translate just a sample for testing
python viina_full_extractor.py --translate --translation-sample 1000
```

### Command Line Options
- `--years` - Specify years to extract (default: 2023 2024 2025)
- `--translate` - Enable English translation (enabled by default)
- `--no-translate` - Disable translation for faster processing
- `--translation-sample N` - Translate only first N headlines per year
- `--max-size N` - Maximum file size in MB (default: 50)
- `--force-download` - Re-download data files even if they exist
- `--verbose` - Enable detailed logging

## Output Files and Structure

### File Organization
```
output/
└── monthly/
    ├── viina_incidents_202301.csv    # January 2023 (4.4 MB, 14,164 incidents)
    ├── viina_incidents_202302.csv    # February 2023 (4.5 MB, 12,810 incidents)
    ├── viina_incidents_202303.csv    # March 2023 (5.3 MB, 14,831 incidents)
    ├── ...                           # Continue through all months
    └── viina_incidents_202508.csv    # August 2025 (0.6 MB, 2,891 incidents)
```

### CSV File Format
Each CSV file contains exactly **6 columns**:

```csv
datetime,lon,lat,place_name,event_type,headline
2024-01-01 00:00:00,23.916737,49.717495,Pustomyty,uav|aad|loc,На Львівщині по "Шахедах" працювала ППО та мобільні вогневі групи – ОВА.
2024-01-01 00:00:00,36.83098,47.84126,Velyka Novosilka,artillery|loc,На Шахтарському напрямку російські війська обстріляли Вугледар...
```

## Column Specifications

| Column | Type | Description | Example |
|--------|------|-------------|---------|
| `datetime` | TEXT | SQLite-compatible timestamp in UTC | `2024-01-01 14:30:00` |
| `lon` | REAL | Longitude coordinate (WGS84 decimal degrees) | `30.5234` |
| `lat` | REAL | Latitude coordinate (WGS84 decimal degrees) | `50.4501` |
| `place_name` | TEXT | Human-readable location name | `Kyiv` |
| `event_type` | TEXT | Pipe-separated event classifications | `artillery\|civcas\|loc` |
| `headline` | TEXT | Original news article headline (Ukrainian/Russian) | `У Києві лунають вибухи` |

## Event Type Classifications

The `event_type` column contains pipe-separated flags describing different aspects of each incident:

### Primary Weapon/Tactic Types
- **`artillery`** - Artillery strikes, shelling, mortars, rocket systems
- **`airstrike`** - Airstrikes by aircraft (planes, helicopters)
- **`uav`** - Unmanned aerial vehicle attacks (drones like Shahed)
- **`ied`** - Improvised explosive devices, unexplained explosions
- **`aad`** - Air and air defense activities (intercepting missiles/drones)

### Impact and Target Types
- **`civcas`** - Civilian casualties (deaths or injuries)
- **`milcas`** - Military casualties
- **`property`** - Property damage to infrastructure/buildings
- **`control`** - Territory control changes
- **`loc`** - Location-verified incident (most common)

### Alert and Response Types
- **`airalerb`** - Air raid alerts or alarms activated

### Most Common Event Type Combinations

Based on the current dataset (271,613 incidents):

1. **`loc`** (38,921) - General location-based incidents
2. **`artillery|loc`** (33,975) - Artillery strikes at specific locations
3. **`ied|loc`** (8,656) - Explosions at specific locations
4. **`artillery|civcas|loc`** (8,472) - Artillery causing civilian casualties
5. **`airstrike|loc`** (6,196) - Airstrikes at specific locations

**Other Examples:**
- `uav|aad|loc` - Drone attack with air defense response
- `airstrike|ied|property|loc` - Airstrike causing explosions and property damage
- `aad|ied|airalerb|loc` - Air defense activity with explosions and air alerts

## SQLite Database Schema

To import the CSV data into SQLite for analysis:

```sql
-- Create the main incidents table
CREATE TABLE ukraine_incidents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    datetime TEXT NOT NULL,          -- Format: 'YYYY-MM-DD HH:MM:SS'
    longitude REAL NOT NULL,         -- WGS84 decimal degrees
    latitude REAL NOT NULL,          -- WGS84 decimal degrees
    place_name TEXT,                 -- Human-readable location
    event_type TEXT,                 -- Pipe-separated flags
    headline TEXT,                   -- Original headline text
    
    -- Metadata
    source_file TEXT,                -- Which monthly file this came from
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Performance indexes
CREATE INDEX idx_datetime ON ukraine_incidents(datetime);
CREATE INDEX idx_coordinates ON ukraine_incidents(longitude, latitude);
CREATE INDEX idx_place ON ukraine_incidents(place_name);
CREATE INDEX idx_event_type ON ukraine_incidents(event_type);
CREATE INDEX idx_date_only ON ukraine_incidents(date(datetime));
CREATE INDEX idx_year_month ON ukraine_incidents(strftime('%Y-%m', datetime));
```

### Import CSV Data
```sql
-- Import a single monthly file
.mode csv
.headers on
.import "output/monthly/viina_incidents_202401.csv" ukraine_incidents

-- Or import all files with bash loop:
-- for file in output/monthly/*.csv; do
--     sqlite3 ukraine.db ".import '$file' ukraine_incidents"
-- done
```

### Example Queries
```sql
-- Count incidents by month
SELECT strftime('%Y-%m', datetime) as month, COUNT(*) as incidents
FROM ukraine_incidents 
GROUP BY strftime('%Y-%m', datetime) 
ORDER BY month;

-- Find artillery incidents near Kyiv
SELECT datetime, place_name, event_type, headline
FROM ukraine_incidents 
WHERE event_type LIKE '%artillery%' 
  AND latitude BETWEEN 50.0 AND 51.0 
  AND longitude BETWEEN 30.0 AND 31.0
ORDER BY datetime DESC;

-- Count incidents by event type
SELECT event_type, COUNT(*) as count 
FROM ukraine_incidents 
GROUP BY event_type 
ORDER BY count DESC 
LIMIT 10;

-- Civilian casualty incidents
SELECT date(datetime) as date, COUNT(*) as civilian_incidents
FROM ukraine_incidents 
WHERE event_type LIKE '%civcas%'
GROUP BY date(datetime)
ORDER BY date DESC;
```

## Data Quality and Coverage

### Strengths
- **High Geographic Precision**: Coordinates accurate to settlement level
- **Rich Event Classification**: Multi-dimensional incident categorization
- **Temporal Precision**: Hour and minute timestamps available
- **Clean Format**: Only essential columns for easy analysis
- **Comprehensive Coverage**: 271,613 incidents across 32 months

### Limitations
- **Language**: Headlines are in Ukrainian/Russian (translation available but slow)
- **Urban Bias**: Better coverage in populated areas with media presence
- **Reporting Delays**: Incidents may be reported hours/days after occurrence
- **Classification Accuracy**: Machine learning classifications may contain errors

### Coverage Statistics
- **Total Incidents**: 271,613 events (2023-2025)
- **Date Range**: January 1, 2023 - August 27, 2025
- **Geographic Coverage**: All Ukrainian regions
- **File Size**: 82.4 MB total (efficient for analysis)
- **Place Name Success**: ~99% of incidents have location names

## Licensing and Attribution

### VIINA Dataset License
The VIINA dataset is released under the **Open Database License (ODbL)**:
- **Attribution Required**: Must credit VIINA project
- **Share-Alike**: Derivative databases must use same license
- **Commercial Use**: Allowed with proper attribution

### Required Citation
```
Zhukov, Yuri M. (2023). "VIINA: Violent Incident Information from News Articles." 
University of Michigan. https://github.com/zhukovyuri/VIINA
```

## File Structure

```
ukraine-violence-data/
├── viina_full_extractor.py          # Main extraction tool
├── show_sample.py                   # Display sample data
├── validate_csv.py                  # CSV validation tool
├── requirements.txt                 # Python dependencies
├── requirements_translation.txt     # Translation dependencies
├── VIINA_DATASET_DOCUMENTATION.md   # This documentation
├── viina_data/                      # Downloaded raw data cache
│   ├── event_info_2023.zip
│   ├── event_info_2024.zip
│   ├── event_info_2025.zip
│   ├── event_labels_2023.zip
│   ├── event_labels_2024.zip
│   ├── event_labels_2025.zip
│   └── gn_UA_tess.geojson
└── output/                          # Generated clean datasets
    └── monthly/
        ├── viina_incidents_202301.csv
        ├── viina_incidents_202302.csv
        └── ... (32 monthly files total)
```

## Version History

- **v1.0** (Initial): Basic VIINA extraction with daily precision
- **v1.1** (Raw Data): Added precise timestamp extraction
- **v1.2** (Translation): Added English translation capabilities  
- **v1.3** (Clean Format): Streamlined to 6 essential columns
- **v1.4** (Documentation): Complete usage and schema documentation

---

**Disclaimer**: This dataset contains information about violent incidents and may include sensitive content related to ongoing conflicts. Use responsibly and consider the humanitarian implications of your research.

**Last Updated**: August 27, 2025