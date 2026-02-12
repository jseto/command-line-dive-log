import fitparse
import os

def dump_strings(file_path):
    print(f"--- Dumping Strings for {file_path} ---")
    try:
        fitfile = fitparse.FitFile(file_path)
        for msg in fitfile.get_messages():
            for field in msg:
                if isinstance(field.value, str):
                    print(f"[{msg.name}] {field.name}: {field.value}")
                elif isinstance(field.value, bytes):
                    # Try to decode bytes if they look like text
                    try:
                        decoded = field.value.decode('utf-8')
                        if len(decoded) > 3 and all(c.isprintable() for c in decoded):
                             print(f"[{msg.name}] {field.name} (decoded): {decoded}")
                    except:
                        pass
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    dump_strings('ScubaDiving_2026-02-07T07_49_13.fit')
