import fitparse
import sys

def inspect_for_air_data(file_path):
    try:
        fitfile = fitparse.FitFile(file_path)
        print(f"--- Inspecting {file_path} for Tank/Gas Data ---")
        
        # Check specific message types for tank info
        tank_msgs = list(fitfile.get_messages('tank_update'))
        if tank_msgs:
            print(f"[Tank Update Messages] Found {len(tank_msgs)}")
            for i, msg in enumerate(tank_msgs[:3]):
                print(f"  Update {i}:")
                for msg_data in msg:
                    if msg_data.value is not None:
                         print(f"    {msg_data.name}: {msg_data.value} ({msg_data.units})")
        else:
            print("[Tank Update Messages] None found.")
            
        tank_sum_msgs = list(fitfile.get_messages('tank_summary'))
        if tank_sum_msgs:
             print(f"[Tank Summary Messages] Found {len(tank_sum_msgs)}")
             for i, msg in enumerate(tank_sum_msgs):
                print(f"  Summary {i}:")
                for msg_data in msg:
                    if msg_data.value is not None:
                         print(f"    {msg_data.name}: {msg_data.value} ({msg_data.units})")
        else:
             print("[Tank Summary Messages] None found.")
             
        # Also check for 'dive_gas' settings
        gas_msgs = list(fitfile.get_messages('dive_gas'))
        if gas_msgs:
             print(f"[Dive Gas Messages] Found {len(gas_msgs)}")
             for i, msg in enumerate(gas_msgs):
                print(f"  Gas {i}:")
                for msg_data in msg:
                    if msg_data.value is not None:
                         print(f"    {msg_data.name}: {msg_data.value} ({msg_data.units})")
        else:
             print("[Dive Gas Messages] None found.")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        inspect_for_air_data(sys.argv[1])
    else:
        print("Usage: python inspect_tank_data.py <fit_file>")
