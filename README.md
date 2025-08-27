# VIINA Ukraine Violence Data Extractor

This project extracts and processes incident data from the VIINA (Violent Incident Information from News Articles) dataset, focusing on violence and strikes in Ukraine from 2023-2025.

## What it does

The script downloads VIINA data and creates a clean, human-readable dataset with:
- **datetime**: Normalized timestamps (UTC)
- **lon/lat**: Geographic coordinates 
- **event_type**: Human-readable event classifications (airstrike, uav, artillery, etc.)
- **place_name**: Human-readable place names (mapped from geonameid)
- **headline**: News headline/summary text

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Basic usage (extracts 2023-2025 data):
```bash
python viina_data_extractor.py
```

### Custom options:
```bash
# Extract specific years
python viina_data_extractor.py --years 2024 2025

# Custom directories
python viina_data_extractor.py --data-dir my_data --output-dir my_output

# Force re-download existing files
python viina_data_extractor.py --force-download

# Verbose logging
python viina_data_extractor.py --verbose
```

## Output

The script creates:
- `viina_data/`: Downloaded raw data files
- `output/`: Clean CSV dataset
- `viina_ukraine_incidents_2023-2024-2025.csv`: Final processed dataset

## Data Source

Data comes from the [VIINA project](https://github.com/zhukovyuri/VIINA) which provides:
- Near real-time incident data from Ukrainian and Russian media
- Machine learning-based event classification
- Geocoded locations with administrative boundaries

## Event Types

The script extracts these event classifications:
- `airstrike`: Air strikes
- `uav`: Drone/UAV attacks  
- `artillery`: Artillery strikes
- `aad`: Air defense activities
- `firefight`: Ground combat
- `armor`: Armored vehicle incidents
- `ied`: Improvised explosive devices
- `raid`: Military raids
- `property`: Property damage
- `hospital`: Hospital incidents
- `cyber`: Cyber attacks
- `airalert`: Air raid alerts
- `control`: Territorial control changes

## Data Quality

The script:
- Filters out records missing essential data (datetime, coordinates, event type)
- Maps geonameid to human-readable place names
- Normalizes datetime to UTC
- Combines multiple tactic flags into readable event types