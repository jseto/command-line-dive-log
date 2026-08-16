#!/usr/bin/env python3
import os
import json
import argparse
import sys
import re
from datetime import datetime, timezone
import xml.etree.ElementTree as ET
from xml.dom import minidom

# Constants
KELVIN_TO_CELSIUS = 273.15
PASCAL_TO_BAR = 1.0 / 100000.0
DEFAULT_SURFACE_PRESSURE = 101325  # Pa

# Tank Defaults
DEFAULT_TANK_SIZE = "11.1 l"
TANK_INFO = {
    "11.1 l": "AL80",
    "11.3 l": "AL80",
    "13.2 l": "AL100",
    "10.0 l": "Steel 10L",
    "12.0 l": "Steel 12L",
    "15.0 l": "Steel 15L"
}

def lookup_site_by_coords(lat, long):
    if lat is None or long is None:
        return None
        
    known_sites = [
    ]
    
    for k_lat, k_long, name, tolerance in known_sites:
        if abs(lat - k_lat) < tolerance and abs(long - k_long) < tolerance:
            return name
    return None

def parse_notes(notes_str):
    """
    Parses the notes string to extract Dive Master and Buddy information.
    Expected formats:
    - "DM {name}"
    - "DM {name} - {buddy}"
    - "DM {name} buddy {buddy}"
    - "buddies {buddy}"
    """
    if not notes_str:
        return None, None
        
    dm = None
    buddy = None
    
    # Normalize
    notes_clean = notes_str.strip()
    
    # Regex for DM and optional Buddy
    # Matches: "DM John" or "DM John - Jane" or "DM John buddy Jane"
    # We use a non-greedy match for DM name until a separator or end of string
    dm_match = re.search(r"DM\s+(.+?)(?:\s+(?:-|buddy|buddies)\s+(.+))?$", notes_clean, re.IGNORECASE)
    
    if dm_match:
        dm = dm_match.group(1).strip()
        if dm_match.group(2):
            buddy = dm_match.group(2).strip()
    else:
        # Check for just buddy if no DM found
        buddy_match = re.search(r"(?:buddy|buddies)\s+(.+)$", notes_clean, re.IGNORECASE)
        if buddy_match:
            buddy = buddy_match.group(1).strip()
            
    return dm, buddy

def parse_iso8601(time_str):
    """Parses ISO 8601 string to datetime object."""
    try:
        return datetime.fromisoformat(time_str)
    except ValueError:
        # Fallback for older python or weird formats if needed
        # But standard library should handle the example format: "2026-02-14T14:26:11.530+07:00"
        return None

def get_latest_dive_time_from_ssrf(ssrf_path):
    """
    Parses the existing SSRF file to find the latest dive start time.
    Returns a datetime object (timezone-aware) or None if not found/empty.
    """
    if not os.path.exists(ssrf_path):
        return None
    
    try:
        tree = ET.parse(ssrf_path)
        root = tree.getroot()
        latest_time = None
        
        # Iterate all <dive> elements
        # Structure: <dives><dive date='2026-02-14' time='14:26:11' ...>
        for dive in root.findall(".//dive"):
            date_str = dive.get("date")
            time_str = dive.get("time")
            if date_str and time_str:
                # Naive combination, then assume UTC or local?
                # Subsurface usually stores local time in attributes.
                # But without timezone offset in XML, comparison is tricky.
                # However, if we assume the JSON also produces local time, we can compare strings or naive datetimes.
                # Let's try to parse as naive first.
                dt_str = f"{date_str}T{time_str}"
                try:
                    dt = datetime.fromisoformat(dt_str)
                    # If the XML has no tz info, we treat it as naive.
                    # Our JSON has tz info. We should convert JSON time to naive (local) for comparison?
                    # Or better, just rely on file mtime if XML parsing is ambiguous?
                    # No, logic requires content inspection.
                    
                    # Let's assume the stored XML dates are in the local time of the dive.
                    # We will compare against the naive local time of the JSON candidate.
                    if latest_time is None or dt > latest_time:
                        latest_time = dt
                except ValueError:
                    continue
        return latest_time
    except Exception as e:
        print(f"Warning: Could not parse existing SSRF for timestamp: {e}")
        return None

def process_dive(json_file):
    """
    Reads a JSON dive log and returns a dictionary of dive data,
    or None if invalid.
    """
    try:
        with open(json_file, 'r') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error reading {json_file}: {e}")
        return None

    device_log = data.get("DeviceLog")
    if not device_log:
        return None

    header = device_log.get("Header", {})
    samples = device_log.get("Samples", [])
    
    # Extract Header Info
    start_time_iso = header.get("DateTime")
    if not start_time_iso:
        return None

    start_dt = parse_iso8601(start_time_iso)
    if not start_dt:
        return None
        
    duration_s = header.get("Duration", 0)
    max_depth_m = header.get("Depth", {}).get("Max", 0)
    
    # Device Info
    device_info = header.get("Device", {})
    device_name = device_info.get("Name")
    if not device_name or device_name == "Porvoo":
        device_name = "Suunto Ocean"
    serial_num = device_info.get("SerialNumber", "")
    
    # Extract Notes and parse DM/Buddy
    notes = header.get("Notes", "")
    dive_master, buddy = parse_notes(notes)

    # Location
    location = header.get("DeviceLocation", "Unspecified")
    lat = None
    lon = None

    # Try to find GPS coordinates in Samples (DiveRouteOrigin)
    if "Samples" in device_log:
        for sample in device_log["Samples"]:
            if "DiveRouteOrigin" in sample:
                dro = sample["DiveRouteOrigin"]
                if "Latitude" in dro and "Longitude" in dro:
                    lat = dro["Latitude"]
                    lon = dro["Longitude"]
                    break
    
    # If location is unspecified but we have GPS, try to lookup
    if (location == "Unspecified" or not location) and lat is not None:
        inferred = lookup_site_by_coords(lat, lon)
        if inferred:
            location = inferred
        else:
            location = "Unspecified"

    # Manual Override (copied from fit_to_subsurface)
    if location == "Breakfast Bend":
        location = "North Point"
    if location == "Hin Promate":
        location = "Ba Ngnu South"
    
    # Processing Samples
    # We will bucket samples by rounded second relative to start
    # Subsurface expects <sample time='0:00 min' depth='1.23 m' ...>
    
    # Bucket samples
    buckets = {} # time_offset_s (int) -> dict of fields
    
    # Track pressures for cylinder 0
    cyl0_pressures = []

    # Helper to update bucket
    def update_bucket(offset, key, value):
        if offset < 0: return # specific logic for pre-dive?
        if offset not in buckets:
            buckets[offset] = {}
        buckets[offset][key] = value

    for s in samples:
        t_iso = s.get("TimeISO8601")
        if not t_iso:
            continue
        
        t_dt = parse_iso8601(t_iso)
        if not t_dt:
            continue
            
        # Calculate offset in seconds
        delta = t_dt - start_dt
        offset_s = int(round(delta.total_seconds()))
        
        # Skip negative offsets (pre-dive checks?)
        if offset_s < 0:
            continue

        # Extract fields
        if "Depth" in s:
            update_bucket(offset_s, "depth", s["Depth"])
            
        if "Temperature" in s:
            update_bucket(offset_s, "temp_k", s["Temperature"])

        if "HR" in s:
            # HR appears to be in Hz (e.g. 1.7), convert to BPM later
            hr_val = s["HR"]
            if isinstance(hr_val, (int, float)):
                update_bucket(offset_s, "heartrate_hz", hr_val)
            
        if "Cylinders" in s and isinstance(s["Cylinders"], list) and len(s["Cylinders"]) > 0:
            cyl = s["Cylinders"][0] # Primary cylinder
            p = cyl.get("Pressure")
            if p:
                update_bucket(offset_s, "pressure_pa", p)
                cyl0_pressures.append(p)

    # Determine start and end pressure
    start_pressure_bar = None
    end_pressure_bar = None
    if cyl0_pressures:
        start_pressure_bar = cyl0_pressures[0] * PASCAL_TO_BAR
        end_pressure_bar = cyl0_pressures[-1] * PASCAL_TO_BAR

    # Convert buckets to list of samples
    sorted_offsets = sorted(buckets.keys())
    
    # Post-process buckets to fill missing data using Forward Fill
    final_samples = []
    
    last_depth = None
    # Initialize temp from header if available
    header_temp = header.get("Temperature", {})
    last_temp_k = header_temp.get("Max") or header_temp.get("Min")
    last_pressure_pa = None
    last_hr_hz = None
    
    for offset in sorted_offsets:
        b = buckets[offset]
        
        # Update last seen values if present in this bucket
        if "depth" in b: last_depth = b["depth"]
        if "temp_k" in b: last_temp_k = b["temp_k"]
        if "pressure_pa" in b: last_pressure_pa = b["pressure_pa"]
        if "heartrate_hz" in b: last_hr_hz = b["heartrate_hz"]
        
        # Use forward-filled values
        depth_m = last_depth
        
        temp_c = None
        if last_temp_k is not None:
            temp_c = last_temp_k - KELVIN_TO_CELSIUS
            
        pressure_bar = None
        if last_pressure_pa is not None:
            pressure_bar = last_pressure_pa * PASCAL_TO_BAR
            
        heartrate_bpm = None
        if last_hr_hz is not None:
            heartrate_bpm = int(round(last_hr_hz * 60))

        if depth_m is not None or pressure_bar is not None or temp_c is not None or heartrate_bpm is not None:
            final_samples.append({
                "time_sec": offset,
                "depth_m": depth_m,
                "temp_c": temp_c,
                "pressure_bar": pressure_bar,
                "heartrate_bpm": heartrate_bpm
            })
            
    return {
        "start_dt": start_dt,
        "duration_s": duration_s,
        "max_depth_m": max_depth_m,
        "device_name": device_name,
        "serial": serial_num,
        "samples": final_samples,
        "start_pressure_bar": start_pressure_bar,
        "end_pressure_bar": end_pressure_bar,
        "location": location,
        "lat": lat,
        "lon": lon,
        "filename": os.path.basename(json_file),
        "dive_master": dive_master,
        "buddy": buddy
    }

def generate_ssrf(dives, output_file):
    """
    Generates the SSRF XML file from the list of dives.
    """
    root = ET.Element("divelog", program="subsurface-import", version="3")
    dives_elem = ET.SubElement(root, "dives")
    
    for dive in dives:
        # Date and Time
        dt = dive["start_dt"]
        date_str = dt.strftime("%Y-%m-%d")
        time_str = dt.strftime("%H:%M:%S")
        
        dive_elem = ET.SubElement(dives_elem, "dive", date=date_str, time=time_str)
        dive_elem.set("duration", f"{int(dive['duration_s'] // 60)}:{int(dive['duration_s'] % 60):02d} min")
        
        # Location (if available)
        if dive.get("location") and dive["location"] != "Unspecified":
            ET.SubElement(dive_elem, "location").text = str(dive["location"])
            
        # GPS
        if dive.get("lat") is not None and dive.get("lon") is not None:
             ET.SubElement(dive_elem, "gps").text = f"{dive['lat']:.5f} {dive['lon']:.5f}"

        # Cylinder
        cyl_size = DEFAULT_TANK_SIZE
        cyl_desc = TANK_INFO.get(cyl_size, "unknown")
        
        cyl_attrs = {"size": cyl_size, "description": cyl_desc}
        if dive.get("start_pressure_bar") is not None:
             cyl_attrs["start"] = f"{dive['start_pressure_bar']:.2f} bar"
        if dive.get("end_pressure_bar") is not None:
             cyl_attrs["end"] = f"{dive['end_pressure_bar']:.2f} bar"
        ET.SubElement(dive_elem, "cylinder", **cyl_attrs)

        # Buddy and Divemaster
        if dive.get("buddy"):
            ET.SubElement(dive_elem, "buddy").text = str(dive["buddy"])
        if dive.get("dive_master"):
            ET.SubElement(dive_elem, "divemaster").text = str(dive["dive_master"])

        # Suit and Weights
        ET.SubElement(dive_elem, "suit").text = "Shortie 2mm"
        ET.SubElement(dive_elem, "weightsystem", description="integrated", weight="4.0 kg")
            
        # Computer
        dc = ET.SubElement(dive_elem, "divecomputer", model=dive["device_name"], deviceid=dive["serial"])
        
        # Samples
        for s in dive["samples"]:
            sample_attrs = {
                "time": f"{s['time_sec'] // 60}:{s['time_sec'] % 60:02d} min"
            }
            if s["depth_m"] is not None:
                sample_attrs["depth"] = f"{s['depth_m']:.2f} m"
            if s["temp_c"] is not None:
                sample_attrs["temp"] = f"{s['temp_c']:.1f} C"
            if s["pressure_bar"] is not None:
                sample_attrs["pressure"] = f"{s['pressure_bar']:.2f} bar"
            if s.get("heartrate_bpm") is not None:
                sample_attrs["heartbeat"] = str(s["heartrate_bpm"])
            
            ET.SubElement(dc, "sample", **sample_attrs)
            
    # Write to string
    xml_str = ET.tostring(root, encoding='utf-8')
    parsed = minidom.parseString(xml_str)
    pretty_xml = parsed.toprettyxml(indent="  ")
    
    with open(output_file, "w") as f:
        f.write(pretty_xml)
    print(f"Successfully generated {output_file} with {len(dives)} dives.")

def extract_time_from_filename(filename):
    """
    Extracts a naive datetime from filenames like:
    ScubaDiving_2026-02-05T09_51_41.json or DeviceLog_2026-02-05T09_51_41.json
    """
    match = re.search(r"(\d{4}-\d{2}-\d{2})T(\d{2})_(\d{2})_(\d{2})", filename)
    if match:
        date_part = match.group(1)
        time_part = f"{match.group(2)}:{match.group(3)}:{match.group(4)}"
        try:
            return datetime.fromisoformat(f"{date_part}T{time_part}")
        except ValueError:
            return None
    return None

def main():
    parser = argparse.ArgumentParser(description="Convert JSON dive logs to Subsurface SSRF.")
    parser.add_argument("json_file", nargs="?", default=None, help="Path to a single JSON file to process")
    parser.add_argument("--dir", default=".", help="Directory to scan for JSON files (used when no file is specified)")
    parser.add_argument("--force", action="store_true", help="Process all files, ignoring existing SSRF")
    args = parser.parse_args()
    
    target_dir = args.dir if args.dir else "."
    ssrf_path = os.path.join(target_dir, "subsurface_import.ssrf")
    
    if args.json_file:
        if not os.path.isfile(args.json_file):
            print(f"Error: File '{args.json_file}' not found.")
            return
        json_to_process = [args.json_file]
        print(f"Processing single file: {args.json_file}")
    else:
        # Find JSON files in directory
        all_json_files = []
        for f in os.listdir(target_dir):
            if f.endswith(".json") and ("DeviceLog" in f or "ScubaDiving" in f):
                 all_json_files.append(f)
                 
        if not all_json_files:
            print("No JSON files found.")
            return

        # Check for existing latest dive
        latest_time = None
        if not args.force and os.path.exists(ssrf_path):
            latest_time = get_latest_dive_time_from_ssrf(ssrf_path)
            if latest_time:
                print(f"Last dive in {os.path.basename(ssrf_path)} was on {latest_time}")
        
        json_to_process = []
        for f in all_json_files:
            file_time = extract_time_from_filename(f)
            if args.force or not latest_time or (file_time and file_time > latest_time):
                json_to_process.append(os.path.join(target_dir, f))
                
        if not json_to_process:
            print("No new dives to process.")
            return
        
        print(f"Processing {len(json_to_process)} new dive(s)...")

    new_dives = []
    for jf in json_to_process:
        dive = process_dive(jf)
        if not dive:
            continue
        new_dives.append(dive)
        
    if not new_dives:
        print("No valid dive data found in files.")
        return
        
    # Sort new dives by date
    new_dives.sort(key=lambda x: x["start_dt"])
    
    generate_ssrf(new_dives, ssrf_path)

if __name__ == "__main__":
    main()
