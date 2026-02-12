import fitparse
import sys
import os

def inspect_for_air_data(file_path):
    try:
        fitfile = fitparse.FitFile(file_path)
        print(f"--- Inspecting {file_path} for Tank/Gas Data ---")
        
        # Check specific message types for tank info
        tank_msgs = list(fitfile.get_messages('tank_update'))
        if tank_msgs:
            print(f"\n[Tank Update Messages] Found {len(tank_msgs)}")
            for i, msg in enumerate(tank_msgs[:3]):
                print(f"  Update {i}:")
                for field in msg:
                    if field.value is not None:
                         print(f"    {field.name}: {field.value} ({field.units})")
        else:
            print("\n[Tank Update Messages] None found.")
            
        tank_sum_msgs = list(fitfile.get_messages('tank_summary'))
        if tank_sum_msgs:
             print(f"\n[Tank Summary Messages] Found {len(tank_sum_msgs)}")
             for i, msg in enumerate(tank_sum_msgs):
                print(f"  Summary {i}:")
                for field in msg:
                    if field.value is not None:
                         print(f"    {field.name}: {field.value} ({field.units})")
        else:
             print("\n[Tank Summary Messages] None found.")
             
        # Also check for 'dive_gas' settings
        gas_msgs = list(fitfile.get_messages('dive_gas'))
        if gas_msgs:
             print(f"\n[Dive Gas Messages] Found {len(gas_msgs)}")
             for i, msg in enumerate(gas_msgs):
                print(f"  Gas {i}:")
                for field in msg:
                    if field.value is not None:
                         print(f"    {field.name}: {field.value} ({field.units})")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    files = [f for f in os.listdir('.') if f.endswith('.fit')]
    if files:
        # Check a few files just in case
        for f in files[:3]:
            inspect_for_air_data(f)
    else:
        print("No fit files found.")
