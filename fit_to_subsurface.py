#!/usr/bin/env python3
import os
import argparse
import fitparse
from datetime import datetime, timedelta, timezone
try:
    from zoneinfo import ZoneInfo
except ImportError:
    # Fallback for older python or missing tzdata, though 3.12 has it.
    # Might need `pip install tzdata` on Windows but user is on Linux.
    ZoneInfo = None

import xml.etree.ElementTree as ET
from xml.dom import minidom

# --- Lookup Logic (Same as dive_log.py) ---
def semicircles_to_degrees(semicircles):
    if semicircles is None:
        return None
    return semicircles * (180 / 2**31)

def lookup_site_by_coords(lat, long):
    if lat is None or long is None:
        return None
        
    known_sites = [
        (12.7928, 100.7033, "Koh Rin", 0.01),
        (11.9052, 102.3175, "Hin Raab", 0.004),
        (11.9068, 102.3154, "Blueberry Hills", 0.004),
        (11.8949, 102.2579, "HTMS Chang", 0.005),
        (11.9453, 102.2837, "Hin Luk Bat", 0.005),
        (11.7844, 102.3948, "Koh Yak Lek", 0.005),
        (11.7912, 102.3995, "Three Fingers", 0.005),
        (11.95, 102.28, "Koh Chang Area", 0.05),
        (11.89, 102.26, "Koh Chang Area", 0.05),
        (11.79, 102.40, "Koh Rang Area", 0.05),
        (6.5120, 99.3182, "Adang National Park", 0.01),
        (6.4879, 99.3313, "Talang Step", 0.005),
        (6.5279, 99.3254, "Koh Adang Waterfall", 0.005),
        (6.4850, 99.3355, "Stonehenge", 0.005),
        (6.4835, 99.3140, "Koh Usen", 0.005),
        (6.5489, 99.3518, "Koh Talu", 0.005),
        (6.5605, 99.3505, "Bubu", 0.005),
        (6.52, 99.32, "Tarutao/Adang Area", 0.05),
        (7.4288, 98.8960, "Koh Ha 3-4", 0.004),
        (7.4225, 98.8894, "Koh Ha Yai", 0.004),
        (7.4339, 98.8971, "Koh Ha 1 (Nuea)", 0.004),
        (7.4298, 98.8969, "Koh Ha 2", 0.004),
        (7.1522, 98.8216, "Hin Daeng / Hin Muang", 0.02),
        (7.43, 98.90, "Koh Ha Area", 0.05),
        (7.6341, 98.8163, "Hin Bida", 0.005),
        (7.6913, 98.7775, "HTMS Kled Gaeo", 0.005),
        (7.6532, 98.7649, "Koh Bida Nok", 0.005),
        (7.6916, 98.7674, "Phi Phi Leh Wall", 0.005),
        (7.7998, 98.6264, "Shark Point", 0.005),
        (7.7973, 98.5304, "Koh Doc Mai", 0.005),
        (7.8021, 98.6428, "King Cruiser Area", 0.02),
        (8.5701, 97.6438, "Zodiac (Similan)", 0.005),
        (8.6750, 97.6470, "Ba Ngnu South", 0.005),
        (8.6826, 97.6450, "North Point", 0.005),
        (8.8276, 97.7965, "Koh Bon (West/Ridge)", 0.005),
        (8.8298, 97.7978, "Koh Bon (North)", 0.005),
        (9.0634, 97.8155, "Koh Tachai", 0.01),
        (9.3642, 98.0223, "Richelieu Rock", 0.01),
        (8.67, 97.64, "Similan Islands (Central)", 0.05),
        (8.57, 97.64, "Similan Islands (South)", 0.05),
    ]
    
    for k_lat, k_long, name, tolerance in known_sites:
        if abs(lat - k_lat) < tolerance and abs(long - k_long) < tolerance:
            return name
    return None

# --- Extraction Logic ---

def process_fit_file(file_path, target_tz=None):
    try:
        fitfile = fitparse.FitFile(file_path)
        
        # Get Session
        session_msgs = list(fitfile.get_messages('session'))
        if not session_msgs:
            return None
        session = session_msgs[0]
        
        def get_val(msg, field):
            val = msg.get_value(field)
            return val if val is not None else None

        start_time = get_val(session, 'start_time')
        if not start_time:
            return None

        # Convert Timezone
        # start_time is typically UTC (naive)
        if start_time.tzinfo is None:
            start_time = start_time.replace(tzinfo=timezone.utc)
        
        # Convert to target timezone (or system local if target_tz is None)
        # Note: If target_tz is None, astimezone(None) converts to system local time.
        start_time = start_time.astimezone(target_tz)
            
        # Basic Info
        dive_data = {
            'date': start_time.strftime('%Y-%m-%d'),
            'time': start_time.strftime('%H:%M:%S'),
            'duration_sec': get_val(session, 'total_elapsed_time'),
            'max_depth': get_val(session, 'max_depth'),
            'mean_depth': get_val(session, 'avg_depth'),
            'air_temp': get_val(session, 'avg_temperature'), # Using avg as water temp usually
            'water_temp': get_val(session, 'avg_temperature'),
            'samples': []
        }
        
        # Location
        lat = semicircles_to_degrees(get_val(session, 'start_position_lat'))
        long = semicircles_to_degrees(get_val(session, 'start_position_long'))
        
        # Fallback to records for coords if missing
        if lat is None or long is None:
             for record in fitfile.get_messages('record'):
                r_lat = get_val(record, 'position_lat')
                r_long = get_val(record, 'position_long')
                if r_lat is not None and r_long is not None:
                    lat = semicircles_to_degrees(r_lat)
                    long = semicircles_to_degrees(r_long)
                    break

        dive_data['lat'] = lat
        dive_data['long'] = long
        
        # Site Name
        site_name = get_val(session, 'description')
        inferred = lookup_site_by_coords(lat, long)
        
        if site_name:
            dive_data['location'] = site_name
        elif inferred:
            dive_data['location'] = inferred
        else:
            dive_data['location'] = "Unknown Location"

        # Manual Override
        if dive_data['location'] == "Breakfast Bend":
            dive_data['location'] = "North Point"
        if dive_data['location'] == "Hin Promate":
            dive_data['location'] = "Ba Ngnu South"

        # Samples (Depth Profile)
        # Iterate all records
        for record in fitfile.get_messages('record'):
            timestamp = get_val(record, 'timestamp')
            depth = get_val(record, 'depth')
            temp = get_val(record, 'temperature')
            
            if timestamp and depth is not None:
                # We calculate offset relative to start_time.
                # timestamp from fitparse is also naive UTC.
                if timestamp.tzinfo is None:
                    timestamp = timestamp.replace(tzinfo=timezone.utc)
                
                # We don't need to convert timestamp to local for offset calculation
                # as long as both are aware and in same (or convertible) zones.
                # But start_time is now converted. 
                # Let's convert timestamp too to be safe/consistent, though offset shouldn't change.
                timestamp = timestamp.astimezone(target_tz)

                offset = (timestamp - start_time).total_seconds()
                sample = {
                    'time_sec': offset,
                    'depth': depth,
                    'temp': temp
                }
                dive_data['samples'].append(sample)
                
        return dive_data

    except Exception as e:
        print(f"Error parsing {file_path}: {e}")
        return None

# --- XML Generation ---

def create_dive_element(parent, d):
    dive_elem = ET.SubElement(parent, "dive")
    dive_elem.set("date", d['date'])
    dive_elem.set("time", d['time'])
    if d['duration_sec']:
        # Subsurface likes "mm:ss min"
        minutes = int(d['duration_sec'] // 60)
        seconds = int(d['duration_sec'] % 60)
        dive_elem.set("duration", f"{minutes}:{seconds:02d} min")
        
    # Location
    if d['location']:
        loc = ET.SubElement(dive_elem, "location")
        loc.text = d['location']
        
    # GPS
    if d['lat'] is not None and d['long'] is not None:
        gps = ET.SubElement(dive_elem, "gps")
        gps.text = f"{d['lat']:.5f} {d['long']:.5f}"
        
    # Dive Computer / Profile
    dc = ET.SubElement(dive_elem, "divecomputer", model="Suunto Ocean")
    
    # Summary stats inside DC
    if d['max_depth']:
        dc.set("max_depth", f"{d['max_depth']:.2f} m")
    if d['mean_depth']:
        dc.set("mean_depth", f"{d['mean_depth']:.2f} m")
    if d['water_temp']:
        # Subsurface uses attribute on dive or divecomputer? Usually divecomputer for water
        ET.SubElement(dc, "temperature", water=f"{d['water_temp']:.1f} C")
        
    # Samples
    for s in d['samples']:
        # time in min:sec
        mins = int(s['time_sec'] // 60)
        secs = int(s['time_sec'] % 60)
        time_str = f"{mins}:{secs:02d} min"
        
        attribs = {'time': time_str, 'depth': f"{s['depth']:.2f} m"}
        if s['temp'] is not None:
            attribs['temp'] = f"{s['temp']:.1f} C"
            
        ET.SubElement(dc, "sample", **attribs)
    return dive_elem

def generate_subsurface_xml(dives, output_file):
    root = ET.Element("divelog", program="subsurface", version="3")
    dives_elem = ET.SubElement(root, "dives")
    
    for d in dives:
        create_dive_element(dives_elem, d)

    # Pretty print
    xmlstr = minidom.parseString(ET.tostring(root)).toprettyxml(indent="  ")
    
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(xmlstr)
        
    print(f"Successfully generated {output_file} with {len(dives)} dives.")

def get_last_dive_time(xml_file):
    try:
        tree = ET.parse(xml_file)
        root = tree.getroot()
        dives_elem = root.find("dives")
        if dives_elem is None:
            return None, None
        
        last_dt = None
        for dive in dives_elem.findall("dive"):
            date_str = dive.get("date")
            time_str = dive.get("time")
            if date_str and time_str:
                try:
                    dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M:%S")
                    if last_dt is None or dt > last_dt:
                        last_dt = dt
                except ValueError:
                    continue
        return last_dt, tree
    except Exception as e:
        print(f"Error reading existing XML {xml_file}: {e}")
        return None, None

def main():
    parser = argparse.ArgumentParser(description="Convert FIT files to Subsurface XML.")
    parser.add_argument("input_dir", nargs='?', default='.', help="Directory containing FIT files (default: current directory)")
    parser.add_argument("-f", "--force", action="store_true", help="Force regeneration of all dives, ignoring existing file.")
    parser.add_argument("--timezone", help="Timezone name (e.g. Asia/Bangkok). Default: System local time.")
    args = parser.parse_args()

    input_dir = args.input_dir
    
    if not os.path.isdir(input_dir):
        print(f"Error: Directory '{input_dir}' not found.")
        return

    # Determine Target Timezone
    target_tz = None
    if args.timezone:
        if ZoneInfo:
            try:
                target_tz = ZoneInfo(args.timezone)
            except Exception as e:
                print(f"Error: Invalid timezone '{args.timezone}': {e}")
                return
        else:
            print("Error: 'zoneinfo' module not available. Cannot use named timezones.")
            return
    else:
        # Default to local time. Check if we can/should warn or inform.
        # process_fit_file defaults to astimezone(None) which is local.
        print("Using system local time zone for dives. Use --timezone to override.")

    output_file = os.path.join(input_dir, "subsurface_import.ssrf")
    existing_tree = None
    last_dive_dt = None

    if os.path.exists(output_file) and not args.force:
        print(f"Checking existing file '{output_file}' for incremental update...")
        last_dive_dt, existing_tree = get_last_dive_time(output_file)
        if last_dive_dt:
            print(f"Last recorded dive: {last_dive_dt}")
        else:
            print("Could not determine last dive time. Will process all files.")

    files = [f for f in os.listdir(input_dir) if f.lower().endswith('.fit')]
    files.sort()
    
    print(f"Found {len(files)} FIT files in '{input_dir}'. Parsing...")
    
    new_dives = []
    skipped_count = 0

    for f in files:
        full_path = os.path.join(input_dir, f)
        
        data = process_fit_file(full_path, target_tz=target_tz)
        
        if data:
            # data['date'] and data['time'] are strings in target TZ
            # We construct a naive object for comparison with XML data
            dive_dt = datetime.strptime(f"{data['date']} {data['time']}", "%Y-%m-%d %H:%M:%S")
            
            if last_dive_dt and dive_dt <= last_dive_dt:
                skipped_count += 1
                continue
            
            new_dives.append(data)

    if not new_dives:
        print(f"No new dives found. (Skipped {skipped_count} existing dives)")
        return

    # If we have new dives, we overwrite the output file with ONLY the new dives.
    # This matches the requirement: "only create new dives from the last dive".
    print(f"Writing {len(new_dives)} new dives to {output_file}...")
    generate_subsurface_xml(new_dives, output_file)

if __name__ == "__main__":
    main()
