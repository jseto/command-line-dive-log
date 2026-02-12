#!/usr/bin/env python3
import os
import argparse
import csv
import json
import fitparse
from datetime import datetime, timedelta, timezone

# --- Helper Functions ---

def semicircles_to_degrees(semicircles):
    """Converts Garmin semicircles to decimal degrees."""
    if semicircles is None:
        return None
    return semicircles * (180 / 2**31)

def format_duration(seconds):
    """Formats seconds into HH:MM:SS string."""
    if seconds is None:
        return "N/A"
    return str(timedelta(seconds=int(seconds)))

def celcius_to_fahrenheit(celsius):
    if celsius is None:
        return None
    return (celsius * 9/5) + 32

def lookup_site_by_coords(lat, long):
    """
    Infers dive site name based on approximate latitude and longitude.
    """
    if lat is None or long is None:
        return None
        
    # Format: (Lat, Long, Name, Tolerance_Degrees)
    # 0.004 degrees is approx 440m
    # 0.02 degrees is approx 2.2km
    known_sites = [
        # --- Pattaya Area ---
        (12.7928, 100.7033, "Koh Rin", 0.01),
        
        # --- Koh Chang / Koh Rang Area ---
        (11.9052, 102.3175, "Hin Raab", 0.004),
        (11.9068, 102.3154, "Blueberry Hills", 0.004),
        (11.8949, 102.2579, "HTMS Chang", 0.005),
        (11.9453, 102.2837, "Hin Luk Bat", 0.005),
        (11.7844, 102.3948, "Koh Yak Lek", 0.005),
        (11.7912, 102.3995, "Three Fingers", 0.005),
        (11.95, 102.28, "Koh Chang Area", 0.05), # Fallback
        (11.89, 102.26, "Koh Chang Area", 0.05), # Fallback
        (11.79, 102.40, "Koh Rang Area", 0.05), # Fallback

        # --- Tarutao / Lipe Area ---
        (6.5120, 99.3182, "Adang National Park", 0.01),
        (6.4879, 99.3313, "Talang Step", 0.005),
        (6.5279, 99.3254, "Koh Adang Waterfall", 0.005),
        (6.4850, 99.3355, "Stonehenge", 0.005),
        (6.4835, 99.3140, "Koh Usen", 0.005),
        (6.5489, 99.3518, "Koh Talu", 0.005),
        (6.5605, 99.3505, "Bubu", 0.005),
        (6.52, 99.32, "Tarutao/Adang Area", 0.05), # Fallback

        # --- Koh Ha / Hin Daeng Area ---
        (7.4288, 98.8960, "Koh Ha 3-4", 0.004),
        (7.4225, 98.8894, "Koh Ha Yai", 0.004),
        (7.4339, 98.8971, "Koh Ha 1 (Nuea)", 0.004),
        (7.4298, 98.8969, "Koh Ha 2", 0.004),
        (7.1522, 98.8216, "Hin Daeng / Hin Muang", 0.02),
        (7.43, 98.90, "Koh Ha Area", 0.05), # Fallback

        # --- Phi Phi / Phuket Area ---
        (7.6341, 98.8163, "Hin Bida", 0.005),
        (7.6913, 98.7775, "HTMS Kled Gaeo", 0.005),
        (7.6532, 98.7649, "Koh Bida Nok", 0.005),
        (7.6916, 98.7674, "Phi Phi Leh Wall", 0.005),
        (7.7998, 98.6264, "Shark Point", 0.005),
        (7.7973, 98.5304, "Koh Doc Mai", 0.005),
        (7.8021, 98.6428, "King Cruiser Area", 0.02),

        # --- Similan / Surin Area ---
        (8.5701, 97.6438, "Zodiac (Similan)", 0.005),
        (8.6750, 97.6470, "Ba Ngnu South", 0.005),
        (8.6826, 97.6450, "North Point", 0.005),
        (8.8276, 97.7965, "Koh Bon (West/Ridge)", 0.005),
        (8.8298, 97.7978, "Koh Bon (North)", 0.005),
        (9.0634, 97.8155, "Koh Tachai", 0.01),
        (9.3642, 98.0223, "Richelieu Rock", 0.01),
        (8.67, 97.64, "Similan Islands (Central)", 0.05), # Fallback
        (8.57, 97.64, "Similan Islands (South)", 0.05), # Fallback
    ]
    
    for k_lat, k_long, name, tolerance in known_sites:
        if abs(lat - k_lat) < tolerance and abs(long - k_long) < tolerance:
            return name
            
    return None

def adjust_to_local(utc_dt):
    """Converts a naive UTC datetime object to the local system time."""
    if utc_dt is None:
        return None
    # Calculate offset between local time and UTC using non-deprecated methods
    now_timestamp = datetime.now().timestamp()
    local_now = datetime.fromtimestamp(now_timestamp)
    utc_now = datetime.fromtimestamp(now_timestamp, timezone.utc).replace(tzinfo=None)
    offset = local_now - utc_now
    return utc_dt + offset

def get_fit_data(file_path):
    """Parses a single .fit file and extracts relevant dive metrics."""
    try:
        fitfile = fitparse.FitFile(file_path)
        
        # We primarily want data from the 'session' message
        session_messages = list(fitfile.get_messages('session'))
        
        if not session_messages:
            return None

        session = session_messages[0]
        
        data = {}
        
        def get_val(msg, field_name):
            val = msg.get_value(field_name)
            return val if val is not None else None

        # Basic Metrics
        data['filename'] = os.path.basename(file_path)
        
        # Convert Start Time to Local
        utc_start = get_val(session, 'start_time')
        data['start_time'] = adjust_to_local(utc_start)
        
        data['total_elapsed_time'] = get_val(session, 'total_elapsed_time') # seconds
        data['max_depth'] = get_val(session, 'max_depth') # meters
        data['avg_depth'] = get_val(session, 'avg_depth') # meters
        data['avg_temperature'] = get_val(session, 'avg_temperature') # celsius
        data['min_temperature'] = get_val(session, 'min_temperature') # celsius
        data['max_temperature'] = get_val(session, 'max_temperature') # celsius
        
        # Location Data
        data['site_name'] = get_val(session, 'description')
        data['start_lat'] = semicircles_to_degrees(get_val(session, 'start_position_lat'))
        data['start_long'] = semicircles_to_degrees(get_val(session, 'start_position_long'))
        
        # If avg_depth is missing or coordinates are missing, scan records
        if data['avg_depth'] is None or (data['start_lat'] is None or data['start_long'] is None):
            depth_sum = 0
            depth_count = 0
            
            need_depth = data['avg_depth'] is None
            need_coords = data['start_lat'] is None or data['start_long'] is None
            
            for record in fitfile.get_messages('record'):
                # Check if we have everything we need
                if not need_depth and not need_coords:
                    break
                
                # Handle Depth Calculation
                if need_depth:
                    depth = get_val(record, 'depth')
                    if depth is not None and depth > 0:
                        depth_sum += depth
                        depth_count += 1
                
                # Handle Coordinate Extraction
                if need_coords:
                    lat = get_val(record, 'position_lat')
                    long = get_val(record, 'position_long')
                    if lat is not None and long is not None:
                        data['start_lat'] = semicircles_to_degrees(lat)
                        data['start_long'] = semicircles_to_degrees(long)
                        need_coords = False # Found coords, stop looking for them

            # Finalize Avg Depth
            if data['avg_depth'] is None and depth_count > 0:
                data['avg_depth'] = depth_sum / depth_count
        
        # Always infer site from coordinates for reference
        data['inferred_site'] = lookup_site_by_coords(data['start_lat'], data['start_long'])

        # Site Name Inference for main column if missing
        if not data['site_name']:
            if data['inferred_site']:
                data['site_name'] = f"{data['inferred_site']}*" # Mark as inferred
            elif data['start_lat'] and data['start_long']:
                data['site_name'] = f"{data['start_lat']:.4f}, {data['start_long']:.4f}"
            else:
                data['site_name'] = "Unknown Location"
        
        # Manual Override: Rename Breakfast Bend to North Point
        if data['site_name'] == "Breakfast Bend":
            data['site_name'] = "North Point"
        if data['site_name'] == "Hin Promate":
            data['site_name'] = "Ba Ngnu South"
                
        return data

    except Exception as e:
        return {'filename': os.path.basename(file_path), 'error': str(e)}

# --- Output Handlers ---

def print_table(dives):
    """Prints a formatted ASCII table to the console."""
    # Define headers and widths
    headers = [
        ("Date", 12),
        ("Time", 10),
        ("Dive Site", 30),
        ("Inferred Site", 30),
        ("Coordinates", 20),
        ("Dur", 10),
        ("Max Depth", 10),
        ("Avg Depth", 10),
        ("Temp(C)", 8)
    ]
    
    # Print Header
    header_str = " | ".join(f"{h[0]:<{h[1]}}" for h in headers)
    separator = "-+-".join("-" * h[1] for h in headers)
    print(header_str)
    print(separator)
    
    for dive in dives:
        if 'error' in dive:
            print(f"{dive['filename']}: Error - {dive['error']}")
            continue
            
        start_time = dive.get('start_time')
        date_str = start_time.strftime('%Y-%m-%d') if start_time else "N/A"
        time_str = start_time.strftime('%H:%M:%S') if start_time else "N/A"
        
        lat = dive.get('start_lat')
        long = dive.get('start_long')
        coord_str = f"{lat:.4f}, {long:.4f}" if lat is not None and long is not None else "N/A"
        
        print(f"{date_str:<12} | "
              f"{time_str:<10} | "
              f"{dive.get('site_name', 'Unknown'):<30} | "
              f"{dive.get('inferred_site') or '-':<30} | "
              f"{coord_str:<20} | "
              f"{format_duration(dive.get('total_elapsed_time')):<10} | "
              f"{dive.get('max_depth') or 0:<10.2f} | "
              f"{dive.get('avg_depth') or 0:<10.2f} | "
              f"{dive.get('avg_temperature') or 0:<8.1f}")

    print(separator)
    print(f"Total Dives Processed: {len(dives)}")

def export_to_csv(dives, filename):
    """Exports dive data to a CSV file."""
    fieldnames = ['filename', 'date', 'time', 'site_name', 'inferred_site', 'duration_seconds', 'duration_formatted', 
                  'max_depth_m', 'avg_depth_m', 'avg_temp_c', 'lat', 'long']
    
    with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        
        for dive in dives:
            if 'error' in dive:
                continue
                
            start_time = dive.get('start_time')
            writer.writerow({
                'filename': dive.get('filename'),
                'date': start_time.strftime('%Y-%m-%d') if start_time else "",
                'time': start_time.strftime('%H:%M:%S') if start_time else "",
                'site_name': dive.get('site_name'),
                'inferred_site': dive.get('inferred_site'),
                'duration_seconds': dive.get('total_elapsed_time'),
                'duration_formatted': format_duration(dive.get('total_elapsed_time')),
                'max_depth_m': dive.get('max_depth'),
                'avg_depth_m': dive.get('avg_depth'),
                'avg_temp_c': dive.get('avg_temperature'),
                'lat': dive.get('start_lat'),
                'long': dive.get('start_long')
            })
    print(f"Successfully exported {len(dives)} dives to {filename}")

def export_to_json(dives, filename):
    """Exports dive data to a JSON file."""
    
    # Helper to serialize dates
    def json_serial(obj):
        if isinstance(obj, (datetime, datetime.date)):
            return obj.isoformat()
        raise TypeError ("Type %s not serializable" % type(obj))

    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(dives, f, default=json_serial, indent=4)
    print(f"Successfully exported {len(dives)} dives to {filename}")

def export_to_kml(dives, filename):
    """Exports dive data to a KML file for Google Earth/Maps."""
    
    kml_header = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <name>Dive Log</name>
    <Style id="divePoint">
      <IconStyle>
        <Icon>
          <href>http://maps.google.com/mapfiles/kml/shapes/water.png</href>
        </Icon>
      </IconStyle>
    </Style>"""
    
    kml_footer = """  </Document>
</kml>"""
    
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(kml_header + "\n")
        
        for dive in dives:
            if 'error' in dive:
                continue
                
            lat = dive.get('start_lat')
            long = dive.get('start_long')
            
            # Skip if no coordinates
            if lat is None or long is None:
                continue
                
            name = dive.get('site_name') or dive.get('inferred_site') or "Unknown Dive"
            date_str = dive.get('start_time').strftime('%Y-%m-%d %H:%M') if dive.get('start_time') else "N/A"
            max_depth = f"{dive.get('max_depth', 0):.1f}m"
            duration = format_duration(dive.get('total_elapsed_time'))
            
            description = (f"Date: {date_str}\\n"
                           f"Max Depth: {max_depth}\\n"
                           f"Duration: {duration}\\n"
                           f"Temp: {dive.get('avg_temperature', 0):.1f}C")
            
            placemark = f"""    <Placemark>
      <name>{name}</name>
      <description>{description}</description>
      <styleUrl>#divePoint</styleUrl>
      <Point>
        <coordinates>{long},{lat},0</coordinates>
      </Point>
    </Placemark>"""
            f.write(placemark + "\n")
            
        f.write(kml_footer)
    print(f"Successfully exported KML to {filename}")

def calculate_statistics(dives):
    """Calculates summary statistics from the list of dives."""
    valid_dives = [d for d in dives if 'error' not in d]
    if not valid_dives:
        return None
        
    total_dives = len(valid_dives)
    total_seconds = sum(d.get('total_elapsed_time', 0) or 0 for d in valid_dives)
    max_depth_global = max((d.get('max_depth', 0) or 0) for d in valid_dives)
    avg_max_depth = sum((d.get('max_depth', 0) or 0) for d in valid_dives) / total_dives
    avg_duration = total_seconds / total_dives
    
    temps = [d.get('avg_temperature') for d in valid_dives if d.get('avg_temperature') is not None]
    min_temp = min(temps) if temps else None
    max_temp = max(temps) if temps else None
    
    # Calculate Site Rankings
    site_counts = {}
    for d in valid_dives:
        # Prefer manual name, fall back to inferred, then "Unknown"
        name = d.get('site_name') or d.get('inferred_site') or "Unknown Location"
        # Clean up inferred asterisk for grouping if needed, but keeping it distinguishes manual vs inferred
        # Let's group by the raw name used in the log
        site_counts[name] = site_counts.get(name, 0) + 1
        
    sorted_sites = sorted(site_counts.items(), key=lambda item: item[1], reverse=True)
    
    return {
        'total_dives': total_dives,
        'total_time_sec': total_seconds,
        'total_time_str': str(timedelta(seconds=int(total_seconds))),
        'avg_time_str': str(timedelta(seconds=int(avg_duration))),
        'max_depth': max_depth_global,
        'avg_max_depth': avg_max_depth,
        'min_temp': min_temp,
        'max_temp': max_temp,
        'top_sites': sorted_sites
    }

def print_stats_console(stats):
    """Prints statistics to the console."""
    if not stats:
        return
    print("\n" + "="*30)
    print("       DIVE STATISTICS")
    print("="*30)
    print(f" Total Dives:       {stats['total_dives']}")
    print(f" Total Bottom Time: {stats['total_time_str']}")
    print(f" Avg Dive Time:     {stats['avg_time_str']}")
    print(f" Max Depth:         {stats['max_depth']:.2f} m")
    print(f" Avg Max Depth:     {stats['avg_max_depth']:.2f} m")
    if stats['min_temp'] is not None:
        print(f" Temp Range:        {stats['min_temp']:.1f}°C - {stats['max_temp']:.1f}°C")
        
    print("-" * 30)
    print(" TOP DIVE SITES:")
    for site, count in stats['top_sites'][:5]:
        print(f"  {count:<3} - {site}")
    print("="*30 + "\n")

def export_to_markdown(dives, stats, filename="dive_log.md"):
    """Generates a Markdown logbook file."""
    with open(filename, 'w', encoding='utf-8') as f:
        f.write("# Dive Logbook\n\n")
        
        if stats:
            f.write("## Statistics\n")
            f.write(f"- **Total Dives:** {stats['total_dives']}\n")
            f.write(f"- **Total Bottom Time:** {stats['total_time_str']}\n")
            f.write(f"- **Average Dive Time:** {stats['avg_time_str']}\n")
            f.write(f"- **Max Depth:** {stats['max_depth']:.2f} m\n")
            f.write(f"- **Average Max Depth:** {stats['avg_max_depth']:.2f} m\n")
            if stats['min_temp']:
                f.write(f"- **Temperature Range:** {stats['min_temp']:.1f}°C - {stats['max_temp']:.1f}°C\n")
            
            f.write("\n### Top Dive Sites\n")
            f.write("| Rank | Site | Dives |\n")
            f.write("|---|---|---|\n")
            for i, (site, count) in enumerate(stats['top_sites']):
                f.write(f"| {i+1} | {site} | {count} |\n")
            f.write("\n")
        
        f.write("## Dive List\n\n")
        f.write("| Date | Time | Site | Inferred Site | Duration | Max Depth | Temp |\n")
        f.write("|---|---|---|---|---|---|---|\n")
        
        for dive in dives:
            if 'error' in dive:
                continue
            
            start_time = dive.get('start_time')
            date_str = start_time.strftime('%Y-%m-%d') if start_time else "-"
            time_str = start_time.strftime('%H:%M') if start_time else "-"
            site = dive.get('site_name') or "Unknown"
            inferred = dive.get('inferred_site') or "-"
            dur = format_duration(dive.get('total_elapsed_time'))
            max_d = f"{dive.get('max_depth') or 0:.2f}"
            temp = f"{dive.get('avg_temperature') or 0:.1f}"
            
            f.write(f"| {date_str} | {time_str} | {site} | {inferred} | {dur} | {max_d} m | {temp} °C |\n")
            
    print(f"Generated Markdown logbook: {filename}")

# --- Main CLI ---

def main():
    parser = argparse.ArgumentParser(description="Generate a dive logbook from .fit files.")
    parser.add_argument("directory", nargs='?', default=".", help="Directory containing .fit files (default: current dir)")
    parser.add_argument("--format", choices=['console', 'csv', 'json', 'kml'], default='console', help="Output format (default: console)")
    parser.add_argument("--output", help="Output filename (required for csv/json/kml)")
    
    args = parser.parse_args()
    
    if not os.path.isdir(args.directory):
        print(f"Error: Directory '{args.directory}' not found.")
        return

    # Find files
    files = [f for f in os.listdir(args.directory) if f.lower().endswith('.fit')]
    files.sort()
    
    if not files:
        print("No .fit files found in the specified directory.")
        return

    print(f"Processing {len(files)} files in '{args.directory}'...")
    
    dives = []
    for f in files:
        full_path = os.path.join(args.directory, f)
        dive_data = get_fit_data(full_path)
        if dive_data:
            dives.append(dive_data)
            
    # Sort dives by start_time descending (newest first)
    dives.sort(key=lambda x: x.get('start_time') or datetime.min, reverse=True)
            
    # Calculate Statistics
    stats = calculate_statistics(dives)

    # Always generate Markdown file by default
    export_to_markdown(dives, stats, "dive_log.md")

    # Handle Output
    if args.format == 'console':
        print_table(dives)
        print_stats_console(stats)
    elif args.format == 'csv':
        if not args.output:
            args.output = "dive_log.csv"
        export_to_csv(dives, args.output)
    elif args.format == 'json':
        if not args.output:
            args.output = "dive_log.json"
        export_to_json(dives, args.output)
    elif args.format == 'kml':
        if not args.output:
            args.output = "dive_log.kml"
        export_to_kml(dives, args.output)

if __name__ == "__main__":
    main()
