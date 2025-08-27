#!/usr/bin/env python3
"""Display a clean sample of the VIINA dataset"""
import pandas as pd

# Load the data
df = pd.read_csv("output/monthly/viina_incidents_202401.csv", nrows=50)

# Select key columns for display
display_cols = ['datetime', 'lon', 'lat', 'place_name', 'event_type', 'headline']
df_display = df[display_cols].copy()

# Truncate headline for display
df_display['headline'] = df_display['headline'].str[:80] + '...'

# Display
print("VIINA Ukraine Incidents - January 2024 Sample (50 rows)")
print("="*100)

for idx, row in df_display.iterrows():
    print(f"\n[{idx+1}] {row['datetime']}")
    print(f"    📍 {row['place_name']} ({row['lon']:.4f}, {row['lat']:.4f})")
    print(f"    🎯 Event: {row['event_type']}")
    print(f"    📰 {row['headline']}")
    
    if idx >= 9:  # Show first 10 in detail
        break

print("\n" + "="*100)
print("\nRemaining 40 rows in tabular format:")
print("-"*100)

# Show remaining as table
remaining = df_display.iloc[10:50].copy()
remaining['headline'] = remaining['headline'].str[:40] + '...'

pd.set_option('display.max_rows', 40)
pd.set_option('display.max_columns', 6)
pd.set_option('display.width', 120)
pd.set_option('display.max_colwidth', 40)

print(remaining.to_string(index=False))