import fitparse
import os

def scan_descriptions():
    files = [f for f in os.listdir('.') if f.endswith('.fit')]
    files.sort()
    
    print(f"{'Filename':<40} | {'Field':<15} | {'Value'}")
    print("-" * 100)
    
    for f in files:
        try:
            fitfile = fitparse.FitFile(f)
            # Check session
            for msg in fitfile.get_messages('session'):
                for field in msg:
                    # check for string values or specific field names
                    if isinstance(field.value, str):
                        print(f"{f:<40} | {field.name:<15} | {field.value}")
                    elif field.name in ['message', 'comment', 'notes']:
                        print(f"{f:<40} | {field.name:<15} | {field.value}")
                        
            # Check for separate 'comment' or 'message' messages
            for msg in fitfile.get_messages('message'):
                 for field in msg:
                     if field.name == 'message':
                         print(f"{f:<40} | message_msg     | {field.value}")

        except Exception as e:
            pass

if __name__ == "__main__":
    scan_descriptions()
