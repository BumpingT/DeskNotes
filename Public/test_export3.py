import sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Test the backup_service.save_text_file function directly
sys.path.insert(0, 'C:/project/DeskNotes/Public')
from backup_service import save_text_file

# Lets see what pywebview expects
import webview
# Check the signature
import inspect
sig = inspect.signature(webview.windows[0].create_file_dialog) if webview.windows else print("No windows")
print('save_text_file params:', inspect.signature(save_text_file))

# Just test the filter pattern format
desc = '文本文件'
ext = '.txt'
pattern = f'{desc} (*.{ext})'
print(f'Pattern: {pattern}')

# What about without the extra asterisk
desc2 = '文本文件'
ext2 = 'txt'
pattern2 = f'{desc2} (*.{ext2})'
print(f'Pattern2: {pattern2}')
