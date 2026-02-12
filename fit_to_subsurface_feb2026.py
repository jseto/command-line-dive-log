#!/usr/bin/env python3
import os
import fitparse
from datetime import datetime, timedelta
import xml.etree.ElementTree as ET
from xml.dom import minidom

# --- Lookup Logic ---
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

def process_fit_file(file_path):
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
            
        # FILTER: Only dives from Feb 5th, 2026 onwards
        cutoff_date = datetime(2026, 2, 5)
        if start_time < cutoff_date:
            return None

        # Basic Info
        dive_data = {
            'date': start_time.strftime('%Y-%m-%d'),
            'time': start_time.strftime('%H:%M:%S'),
            'duration_sec': get_val(session, 'total_elapsed_time'),
            'max_depth': get_val(session, 'max_depth'),
            'mean_depth': get_val(session, 'avg_depth'),
            'air_temp': get_val(session, 'avg_temperature'),
            'water_temp': get_val(session, 'avg_temperature'),
            'samples': []
        }
        
        # Location
        lat = semicircles_to_degrees(get_val(session, 'start_position_lat'))
        long = semicircles_to_degrees(get_val(session, 'start_position_long'))
        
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

        # Samples (Depth, Temp, HeartRate)
        for record in fitfile.get_messages('record'):
            timestamp = get_val(record, 'timestamp')
            depth = get_val(record, 'depth')
            temp = get_val(record, 'temperature')
            hr = get_val(record, 'heart_rate')
            
            if timestamp and depth is not None:
                offset = (timestamp - start_time).total_seconds()
                sample = {
                    'time_sec': offset,
                    'depth': depth,
                    'temp': temp,
                    'heartrate': hr
                }
                dive_data['samples'].append(sample)
                
        return dive_data

    except Exception as e:
        print(f"Error parsing {file_path}: {e}")
        return None

# --- XML Generation ---

def generate_subsurface_xml(dives, output_file):
    root = ET.Element("divelog", program="subsurface", version="3")
    dives_elem = ET.SubElement(root, "dives")
    
    for d in dives:
        dive_elem = ET.SubElement(dives_elem, "dive")
        dive_elem.set("date", d['date'])
        dive_elem.set("time", d['time'])
        if d['duration_sec']:
            minutes = int(d['duration_sec'] // 60)
            seconds = int(d['duration_sec'] % 60)
            dive_elem.set("duration", f"{minutes}:{seconds:02d} min")
            
        # Default Gear (Added as requested)
        suit = ET.SubElement(dive_elem, "suit")
        suit.text = "Shortie 2mm"
        
        # Weightsystem
        ET.SubElement(dive_elem, "weightsystem", weight="4.0 kg", description="integrated")

        # Location
        if d['location']:
            loc = ET.SubElement(dive_elem, "location")
            loc.text = d['location']
            
        # GPS
        if d['lat'] is not None and d['long'] is not None:
            gps = ET.SubElement(dive_elem, "gps")
            gps.text = f"{d['lat']:.5f} {d['long']:.5f}"
            
        # Dive Computer
        dc = ET.SubElement(dive_elem, "divecomputer", model="Suunto Ocean")
        
        if d['max_depth']:
            dc.set("max_depth", f"{d['max_depth']:.2f} m")
        if d['mean_depth']:
            dc.set("mean_depth", f"{d['mean_depth']:.2f} m")
        if d['water_temp']:
            ET.SubElement(dc, "temperature", water=f"{d['water_temp']:.1f} C")
            
        # Samples
        for s in d['samples']:
            mins = int(s['time_sec'] // 60)
            secs = int(s['time_sec'] % 60)
            time_str = f"{mins}:{secs:02d} min"
            
            attribs = {'time': time_str, 'depth': f"{s['depth']:.2f} m"}
            if s['temp'] is not None:
                attribs['temp'] = f"{s['temp']:.1f} C"
            if s['heartrate'] is not None:
                attribs['heartbeat'] = str(s['heartrate'])
                
            ET.SubElement(dc, "sample", **attribs)

    xmlstr = minidom.parseString(ET.tostring(root)).toprettyxml(indent="  ")
    
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(xmlstr)
        
    print(f"Successfully generated {output_file} with {len(dives)} dives.")

def main():
    files = [f for f in os.listdir('.') if f.lower().endswith('.fit')]
    files.sort()
    
    print(f"Scanning {len(files)} FIT files for dives after 2026-02-05...")
    
    all_dives = []
    for f in files:
        data = process_fit_file(f)
        if data:
            all_dives.append(data)
            
    generate_subsurface_xml(all_dives, "subsurface_import_feb2026.ssrf")

if __name__ == "__main__":
    main()
