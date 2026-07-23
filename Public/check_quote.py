import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/admin.html', 'rb') as f:
    lines = f.readlines()

# Line 487 (index 486)
line = lines[486]

# Find 'Enter' pattern (0x27 0x45 0x6e 0x74 0x65 0x72 0x27)
pattern = b"'Enter'"
idx = line.find(pattern)
if idx < 0:
    print("'Enter' NOT found!")
    # Try finding just Enter
    idx = line.find(b'Enter')
    
if idx >= 0:
    # Show context
    ctx = line[max(0,idx-10):idx+30]
    print('Context around Enter:')
    print(ctx)
    print()
    print('Hex bytes:')
    for i in range(max(0,idx-5), min(len(line), idx+15)):
        b = line[i]
        c = chr(b) if 32 <= b < 127 else '?'
        print(f'  byte {i}: 0x{b:02x} ({c})')
    print()
    
    # Check if single quotes are escaped
    # Look at what's before the first single quote
    quote_pos = idx - 1  # should be the ' before Enter
    if quote_pos >= 0:
        before_byte = line[quote_pos - 1] if quote_pos > 0 else None
        print(f"Quote before Enter at pos {quote_pos}: byte 0x{line[quote_pos]:02x}")
        if before_byte is not None:
            print(f"Byte before quote: 0x{before_byte:02x} ({chr(before_byte) if 32 <= before_byte < 127 else '?'})")
            if before_byte == 0x5c:
                print(">>> ESCAPED with backslash! (OK)")
            else:
                print(">>> NOT ESCAPED! This is the BUG!")
    
    quote2_pos = idx + 6  # should be the ' after Enter
    if quote2_pos < len(line):
        after_byte = line[quote2_pos + 1] if quote2_pos + 1 < len(line) else None
        print(f"Quote after Enter at pos {quote2_pos}: byte 0x{line[quote2_pos]:02x}")
        if after_byte is not None:
            print(f"Byte after quote: 0x{after_byte:02x} ({chr(after_byte) if 32 <= after_byte < 127 else '?'})")
            if after_byte == 0x5c:  # Not possible since quote is after Enter, but checking for before
                pass
            print(">>> Check the characters around Enter in context above")
