import fitparse
import sys

def inspect_all(file_path):
    try:
        fitfile = fitparse.FitFile(file_path)
        print(f"--- Inspecting {file_path} ---")
        
        # List all unique message types found
        msg_types = set()
        for msg in fitfile.get_messages():
            msg_types.add(msg.name)
        
        print("Message Types Found:", msg_types)
        
        # Print contents of potentially relevant messages
        for msg_type in ['session', 'file_id', 'comment', 'message', 'user_profile', 'memo']:
            if msg_type in msg_types:
                print(f"\n[{msg_type} messages]")
                for i, msg in enumerate(fitfile.get_messages(msg_type)):
                    print(f"  Message {i}:")
                    for field in msg:
                        if field.value is not None:
                            print(f"    {field.name}: {field.value}")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    # Use a file likely to have comments
    file_to_check = 'ScubaDiving_2026-02-07T07_49_13.fit'
    inspect_all(file_to_check)
