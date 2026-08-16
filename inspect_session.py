import fitparse
import sys

def inspect_session(file_path):
    try:
        fitfile = fitparse.FitFile(file_path)
        session_msgs = list(fitfile.get_messages('session'))
        if not session_msgs:
            print("No session message found.")
            return

        session = session_msgs[0]
        print("--- Session Fields ---")
        for field in session.fields:
            if field.name:
                print(f"{field.name}: {field.value} (units: {field.units})")
            else:
                print(f"Unknown Field ({field.def_num}): {field.value}")

        # Check device_settings
        settings_msgs = list(fitfile.get_messages('device_settings'))
        if settings_msgs:
            print("\n--- Device Settings ---")
            for msg in settings_msgs:
                for field in msg.fields:
                    if field.name:
                        print(f"{field.name}: {field.value} (units: {field.units})")
                    else:
                        print(f"Unknown Field ({field.def_num}): {field.value}")
        else:
            print("\nNo device_settings message found.")
                
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        inspect_session(sys.argv[1])
    else:
        print("Usage: python inspect_session.py <fit_file>")