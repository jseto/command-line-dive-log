import fitparse
import os

def grep_fit():
    files = [f for f in os.listdir('.') if f.endswith('.fit')]
    files.sort()
    
    keywords = ["DM", "Buddy"]
    
    print(f"Scanning {len(files)} files for keywords: {keywords}")
    
    for f in files:
        try:
            fitfile = fitparse.FitFile(f)
            for msg in fitfile.get_messages():
                for field in msg:
                    if isinstance(field.value, str):
                        for k in keywords:
                            if k in field.value:
                                print(f"\nFOUND in {f}:")
                                print(f"  Message: {msg.name}")
                                print(f"  Field:   {field.name}")
                                print(f"  Value:   {field.value}")
                                return # Found one example, that's enough to know the location
        except Exception as e:
            pass
    print("\nScan complete.")

if __name__ == "__main__":
    grep_fit()
